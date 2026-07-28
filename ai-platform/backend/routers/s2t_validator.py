"""
S2T Validator Router
POST /validate-excel
"""

from fastapi import APIRouter, UploadFile, File, HTTPException
import os, tempfile, logging
from typing import Dict, Any, List
import pandas as pd
import numpy as np
from openai import OpenAI
import uuid
from datetime import datetime
import difflib

# In-memory session store for active validation datasets.
# Key: session_id (str) -> { df: DataFrame, audit: [ {row,col,old,new,timestamp} ], history: [ (ts,score) ] }
SESSIONS: Dict[str, Dict[str, Any]] = {}

logger = logging.getLogger(__name__)
router = APIRouter()
from config import settings

OPENAI_API_KEY = settings.OPENAI_API_KEY


def _validate_df(df: pd.DataFrame) -> Dict[str, Any]:
    errors = []
    warnings = []

    for col in df.columns:
        col_data = df[col]

        # Missing values
        null_count = col_data.isnull().sum()
        if null_count > 0:
            severity = "error" if null_count / len(df) > 0.3 else "warning"
            pct = round((null_count / len(df)) * 100, 2) if len(df) else 0.0
            for idx in col_data[col_data.isnull()].index[:5]:  # cap at 5
                (errors if severity == "error" else warnings).append({
                    "row": int(idx) + 2,
                    "col": col,
                    "issue": f"Missing value in column '{col}' ({pct:.2f}% null)",
                    "fixable": True,
                    "suggested_fix": None,
                    "severity": severity,
                })

        # Duplicates (only for ID-like columns)
        if "id" in col.lower() or "key" in col.lower():
            dupes = col_data.duplicated()
            for idx in col_data[dupes].index[:3]:
                errors.append({
                    "row": int(idx) + 2,
                    "col": col,
                        "issue": f"Duplicate value: '{col_data[idx]}'",
                        "fixable": False,
                        "suggested_fix": None,
                    "severity": "error",
                })

        # Type mismatches (numeric columns with string values)
        if pd.api.types.is_object_dtype(col_data):
            numeric_attempt = pd.to_numeric(col_data, errors="coerce")
            mixed = (numeric_attempt.notna().sum() > 0) and (numeric_attempt.isna().sum() > 0)
            if mixed:
                errors.append({
                    "row": -1,
                    "col": col,
                    "issue": f"Mixed data types detected (numeric + text) in column '{col}'",
                    "fixable": True,
                    "suggested_fix": None,
                    "severity": "error",
                })

        # Case inconsistency in string columns
        if pd.api.types.is_object_dtype(col_data):
            unique_vals = col_data.dropna().unique()
            lower_set = {str(v).lower() for v in unique_vals}
            if len(lower_set) < len(unique_vals):
                warnings.append({
                    "row": -1,
                    "col": col,
                    "issue": f"Case inconsistency detected in column '{col}'",
                    "fixable": True,
                    "suggested_fix": None,
                    "severity": "warning",
                })

    valid_cells = (df.shape[0] * df.shape[1]) - len(errors) - len(warnings)

    return {
        "summary": {
            "total": df.shape[0] * df.shape[1],
            "errors": len(errors),
            "warnings": len(warnings),
            "valid": max(valid_cells, 0),
        },
        "errors": errors[:200],    # cap response size
        "warnings": warnings[:200],
    }


def _get_ai_suggestions(issues: Dict) -> str:
    if not OPENAI_API_KEY:
        return f"Enable OPENAI_API_KEY for {settings.OPENAI_MODEL} validation suggestions."
    client = OpenAI(api_key=OPENAI_API_KEY)
    try:
        prompt = f"These validation issues were found in an Excel file:\nErrors: {issues['errors'][:5]}\nWarnings: {issues['warnings'][:5]}\n\nProvide 4 specific remediation steps."
        resp = client.chat.completions.create(
            model=settings.OPENAI_MODEL,
            messages=[
                {"role": "system", "content": "You are a data quality expert. Be concise and actionable."},
                {"role": "user", "content": prompt},
            ],
            max_tokens=300,
            temperature=0.2,
        )
        return resp.choices[0].message.content
    except Exception as e:
        return f"{settings.OPENAI_MODEL} unavailable: {e}"


def _compute_health_score(summary: Dict[str, int]) -> float:
    """Compute Data Health Score per spec."""
    total = float(summary.get("total", 1))
    affected_errors = float(summary.get("errors", 0))
    affected_warnings = float(summary.get("warnings", 0))
    ERROR_WEIGHT = 2.0
    WARNING_WEIGHT = 0.5

    error_penalty = (affected_errors / total) * 100.0 * ERROR_WEIGHT
    warning_penalty = (affected_warnings / total) * 100.0 * WARNING_WEIGHT
    score = 100.0 - (error_penalty + warning_penalty)
    return max(0.0, min(100.0, round(score, 2)))


def _suggest_fix_for_issue(issue: Dict[str, Any], df: pd.DataFrame):
    """Populate suggested_fix and fixable fields per issue type using heuristics."""
    col = issue.get("col")
    text = issue.get("issue", "")
    # Default
    issue.setdefault("fixable", False)
    issue.setdefault("suggested_fix", None)

    if "Non-standard value" in text or "expected" in text:
        # try fuzzy match to most frequent values
        val = None
        try:
            # extract offending value between quotes
            if "'" in text:
                parts = text.split("'")
                if len(parts) >= 2:
                    val = parts[1]
            col_vals = df[col].dropna().astype(str)
            top = col_vals.value_counts().index.tolist()[:10]
            if val and top:
                best = difflib.get_close_matches(val, top, n=1, cutoff=0.7)
                if best:
                    issue["suggested_fix"] = best[0]
                    issue["fixable"] = True
        except Exception:
            pass

    if "Case inconsistency" in text:
        try:
            col_vals = df[col].dropna().astype(str)
            # choose most frequent exact value
            if not col_vals.empty:
                mode = col_vals.mode().iloc[0]
                issue["suggested_fix"] = mode
                issue["fixable"] = True
        except Exception:
            pass

    if "Invalid date format" in text or "date" in text:
        # Try to parse the value by reading the offending row if present
        try:
            row = issue.get("row")
            if row and row > 0:
                raw = str(df.at[row - 2, col])
                # Try pandas to_datetime
                dt = pd.to_datetime(raw, errors="coerce", dayfirst=False)
                if pd.notna(dt):
                    issue["suggested_fix"] = dt.strftime("%Y-%m-%d")
                    issue["fixable"] = True
                else:
                    # Try swapping day/month
                    parts = [p for p in raw.replace('/', '-').split('-') if p]
                    if len(parts) >= 3:
                        a, b, c = parts[0], parts[1], parts[2]
                        try:
                            swapped = f"{b}-{a}-{c}"
                            dt2 = pd.to_datetime(swapped, errors="coerce", dayfirst=False)
                            if pd.notna(dt2):
                                issue["suggested_fix"] = dt2.strftime("%Y-%m-%d")
                                issue["fixable"] = True
                        except Exception:
                            pass
        except Exception:
            pass

    if "Invalid format: expected numeric" in text or "numeric" in text:
        try:
            row = issue.get("row")
            if row and row > 0:
                raw = df.at[row - 2, col]
                # Suggest null by default; also offer median
                med = pd.to_numeric(df[col], errors="coerce").median()
                if pd.notna(med):
                    issue["suggested_fix"] = med
                    issue["fixable"] = True
                else:
                    issue["suggested_fix"] = None
                    issue["fixable"] = True
        except Exception:
            pass

    if "Exceeds max length" in text or "max length" in text:
        try:
            # parse length
            import re
            m = re.search(r"(\d+)", text)
            row = issue.get("row")
            if m and row and row > 0:
                maxlen = int(m.group(1))
                val = str(df.at[row - 2, col])
                if len(val) > maxlen:
                    issue["suggested_fix"] = val[:maxlen]
                    issue["fixable"] = True
        except Exception:
            pass

    # Missing value was already marked fixable=None in validator earlier; leave as-is
    return issue


@router.post("/validate-excel", summary="Validate Excel file for S2T compliance")
async def validate_excel(file: UploadFile = File(...)):
    ext = os.path.splitext(file.filename)[1].lower()
    if ext != ".xlsx":
        raise HTTPException(400, "Only .xlsx files are supported.")

    content = await file.read()
    with tempfile.NamedTemporaryFile(suffix=".xlsx", delete=False) as tmp:
        tmp.write(content)
        tmp_path = tmp.name

    try:
        df = pd.read_excel(tmp_path, engine="openpyxl")
        logger.info("[validate] stage=validate rows=%s columns=%s", len(df), len(df.columns))
        result = _validate_df(df)

        # augment issues with suggested fixes
        for it in result.get("errors", []) + result.get("warnings", []):
            _suggest_fix_for_issue(it, df)

        logger.info("[validate] stage=validate warnings=%s errors=%s", len(result.get("warnings", [])), len(result.get("errors", [])))

        # store dataframe in session and return session_id for later patching
        session_id = str(uuid.uuid4())
        SESSIONS[session_id] = {
            "df": df.copy(),
            "audit": [],
            "history": [],
        }

        # compute health score and persist
        score = _compute_health_score(result["summary"])
        SESSIONS[session_id]["history"].append((datetime.utcnow().isoformat(), score))

        result["ai_suggestions"] = _get_ai_suggestions(result)
        result["session_id"] = session_id
        result["health_score"] = score
        os.unlink(tmp_path)
        return result
    except Exception as e:
        if os.path.exists(tmp_path):
            os.unlink(tmp_path)
        raise HTTPException(500, str(e))



@router.post("/apply-fix", summary="Apply a suggested fix to an active validation session")
async def apply_fix(payload: Dict[str, Any]):
    """Payload: { session_id, row, col, new_value }
    Returns updated validation result and audit log.
    """
    session_id = payload.get("session_id")
    if not session_id or session_id not in SESSIONS:
        raise HTTPException(400, "Invalid or missing session_id")
    df = SESSIONS[session_id]["df"]
    row = payload.get("row")
    col = payload.get("col")
    new_value = payload.get("new_value")
    if not col or row is None:
        raise HTTPException(400, "row and col required")

    # Normalize row as integer but avoid creating a negative index before branching
    try:
        row_int = int(row)
    except Exception:
        row_int = -9999

    # If row is <= 0 it's a column-level suggestion (e.g., case normalization)
    if row_int <= 0:
        # apply to all matching entries (case-insensitive match to the suggested value)
        changed = []
        for i in df.index:
            try:
                cur = df.at[i, col]
            except Exception:
                continue
            if pd.isna(cur):
                continue
            try:
                if str(cur).lower() == str(new_value).lower():
                    old = cur
                    df.at[i, col] = new_value
                    SESSIONS[session_id]["audit"].append({
                        "row": int(i) + 2,
                        "col": col,
                        "old": old,
                        "new": new_value,
                        "timestamp": datetime.utcnow().isoformat(),
                    })
                    changed.append(i)
            except Exception:
                continue
        if not changed:
            # fallback: set any value that differs only by case to the new_value
            for i in df.index:
                cur = df.at[i, col]
                if pd.isna(cur):
                    continue
                if str(cur).lower() == str(new_value).lower():
                    continue
                # if lower versions collide (same lower), normalize
                try:
                    if str(cur).lower() in [str(v).lower() for v in df[col].dropna().unique()]:
                        old = cur
                        df.at[i, col] = new_value
                        SESSIONS[session_id]["audit"].append({
                            "row": int(i) + 2,
                            "col": col,
                            "old": old,
                            "new": new_value,
                            "timestamp": datetime.utcnow().isoformat(),
                        })
                except Exception:
                    continue
    else:
        idx = row_int - 2
        old = df.at[idx, col]
        # attempt type coercion when numeric
        try:
            if pd.api.types.is_numeric_dtype(df[col]):
                new_parsed = pd.to_numeric(new_value, errors="coerce")
                df.at[idx, col] = new_parsed
            else:
                df.at[idx, col] = new_value
        except Exception:
            df.at[idx, col] = new_value
        # record audit
        SESSIONS[session_id]["audit"].append({
            "row": row,
            "col": col,
            "old": old,
            "new": new_value,
            "timestamp": datetime.utcnow().isoformat(),
        })

    # revalidate only this column (simple approach: re-run full validator for now)
    result = _validate_df(df)
    for it in result.get("errors", []) + result.get("warnings", []):
        _suggest_fix_for_issue(it, df)
    score = _compute_health_score(result["summary"])
    SESSIONS[session_id]["history"].append((datetime.utcnow().isoformat(), score))
    result["session_id"] = session_id
    result["health_score"] = score
    result["audit"] = SESSIONS[session_id]["audit"]
    return result


@router.post("/apply-all-warnings", summary="Apply suggested fixes for all warnings in a session")
async def apply_all_warnings(payload: Dict[str, Any]):
    session_id = payload.get("session_id")
    if not session_id or session_id not in SESSIONS:
        raise HTTPException(400, "Invalid or missing session_id")
    df = SESSIONS[session_id]["df"]
    # find current warnings
    current = _validate_df(df)
    warnings = current.get("warnings", [])
    applied = 0
    for w in warnings:
        if w.get("fixable") and w.get("suggested_fix") is not None:
            row = w.get("row")
            col = w.get("col")
            try:
                idx = int(row) - 2
            except Exception:
                idx = -1
            if idx < 0:
                # column-level: apply across matching values
                for i in df.index:
                    cur = df.at[i, col]
                    if pd.isna(cur):
                        continue
                    if str(cur).lower() == str(w.get("suggested_fix")).lower():
                        old = cur
                        df.at[i, col] = w.get("suggested_fix")
                        SESSIONS[session_id]["audit"].append({
                            "row": int(i) + 2,
                            "col": col,
                            "old": old,
                            "new": w.get("suggested_fix"),
                            "timestamp": datetime.utcnow().isoformat(),
                        })
                        applied += 1
            else:
                old = df.at[idx, col]
                df.at[idx, col] = w.get("suggested_fix")
                SESSIONS[session_id]["audit"].append({
                    "row": row,
                    "col": col,
                    "old": old,
                    "new": w.get("suggested_fix"),
                    "timestamp": datetime.utcnow().isoformat(),
                })
                applied += 1

    result = _validate_df(df)
    for it in result.get("errors", []) + result.get("warnings", []):
        _suggest_fix_for_issue(it, df)
    score = _compute_health_score(result["summary"])
    SESSIONS[session_id]["history"].append((datetime.utcnow().isoformat(), score))
    result["session_id"] = session_id
    result["health_score"] = score
    result["audit"] = SESSIONS[session_id]["audit"]
    result["applied_count"] = applied
    return result


@router.post("/undo-fixes", summary="Undo last N applied fixes in a session")
async def undo_fixes(payload: Dict[str, Any]):
    session_id = payload.get("session_id")
    n = int(payload.get("n", 1))
    if not session_id or session_id not in SESSIONS:
        raise HTTPException(400, "Invalid or missing session_id")
    audit = SESSIONS[session_id]["audit"]
    if not audit:
        return {"message": "No fixes to undo", "audit": audit}
    to_undo = audit[-n:]
    # reverse apply
    for entry in reversed(to_undo):
        row = int(entry["row"]) - 2
        col = entry["col"]
        old = entry["old"]
        SESSIONS[session_id]["df"].at[row, col] = old
    # remove from audit
    SESSIONS[session_id]["audit"] = audit[:-n]
    df = SESSIONS[session_id]["df"]
    result = _validate_df(df)
    for it in result.get("errors", []) + result.get("warnings", []):
        _suggest_fix_for_issue(it, df)
    score = _compute_health_score(result["summary"])
    SESSIONS[session_id]["history"].append((datetime.utcnow().isoformat(), score))
    result["session_id"] = session_id
    result["health_score"] = score
    result["audit"] = SESSIONS[session_id]["audit"]
    return result
