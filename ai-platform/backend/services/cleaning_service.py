"""
Auto Data Cleaning Engine
Supports: CSV, Excel, JSON, TXT
Operations: deduplication, null handling, type fixing, outlier removal,
            text normalization, column standardization, categorical encoding
AI enhancement suggestions
"""

import os
import io
import re
import json
import logging
from typing import Dict, Any, Optional
from pathlib import Path

import pandas as pd
import numpy as np
from scipy import stats
from openai import OpenAI

from config import settings
from services.kpi_service import (
    COST_PATTERNS,
    REVENUE_PATTERNS,
    _find_best_column,
    audit_row_count_changes,
    build_data_model,
    detect_schema,
    infer_dataset_domain,
)
from services.validation_service import validate_dataset

logger = logging.getLogger(__name__)
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")


def load_dataframe(path: str, ext: str) -> pd.DataFrame:
    loaders = {
        ".csv":  lambda: pd.read_csv(path, encoding="utf-8", on_bad_lines="skip"),
        ".xlsx": lambda: pd.read_excel(path, engine="openpyxl"),
        ".json": lambda: pd.read_json(path),
        ".txt":  lambda: pd.read_csv(path, sep="\t", encoding="utf-8"),
    }
    if ext not in loaders:
        raise ValueError(f"Unsupported file: {ext}")
    return loaders[ext]()


def standardize_column_names(df: pd.DataFrame) -> pd.DataFrame:
    """snake_case, strip whitespace, remove special chars"""
    df.columns = [
        re.sub(r"[^\w]", "_", col.strip().lower().replace(" ", "_"))
        .strip("_")
        for col in df.columns
    ]
    return df


def remove_duplicates(df: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    before = len(df)
    df = df.drop_duplicates()
    audit_row_count_changes("remove_duplicates", before, len(df), reason="Dropped duplicate rows")
    return df, before - len(df)


def _is_id_column(name: str) -> bool:
    return bool(re.search(r"\b(id|code|key)\b", name, flags=re.IGNORECASE))


def _cast_numeric_series(series: pd.Series) -> pd.Series:
    numeric = pd.to_numeric(series.astype(str).str.replace(",", ""), errors="coerce")
    if numeric.notna().all():
        if (numeric.dropna() % 1 == 0).all():
            return numeric.astype("Int64")
        return numeric.astype("Float64")
    return series


def fill_missing_values(df: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    before = len(df)
    count = int(df.isnull().sum().sum())
    summary = []

    for col in df.columns:
        missing = int(df[col].isnull().sum())
        if missing == 0:
            continue

        strategy = "unknown"
        is_id = _is_id_column(col)

        if is_id:
            df[col] = df[col].ffill()
            if df[col].isnull().any():
                df[col] = df[col].bfill().fillna("Unknown")
            strategy = "ffill (ID-like column)"

        elif pd.api.types.is_numeric_dtype(df[col]):
            null_pct = missing / len(df)
            if null_pct < 0.05:
                strategy = "median"
                fill_value = df[col].median()
            elif null_pct <= 0.20:
                strategy = "mean"
                fill_value = df[col].mean()
            else:
                mode = df[col].mode()
                strategy = "mode" if not mode.empty else "placeholder 0"
                fill_value = mode[0] if not mode.empty else 0

            df[col] = df[col].fillna(fill_value)
            df[col] = _cast_numeric_series(df[col])

        elif pd.api.types.is_categorical_dtype(df[col]) or df[col].dtype == object:
            if is_id:
                df[col] = df[col].ffill()
                if df[col].isnull().any():
                    df[col] = df[col].bfill().fillna("Unknown")
                strategy = "ffill (ID-like column)"
            else:
                strategy = "fill Unknown"
                df[col] = df[col].fillna("Unknown")

            # Attempt numeric coercion after filling strings if the values are still numeric-like.
            df[col] = _cast_numeric_series(df[col])

        else:
            df[col] = df[col].ffill()
            strategy = "ffill"

        summary.append((col, missing, strategy))
        logger.info(
            "Null handling: column=%s, null_count=%s, strategy=%s",
            col,
            missing,
            strategy,
        )

    audit_row_count_changes("fill_missing_values", before, len(df), reason="Filled null values without dropping rows")
    if summary:
        logger.info(
            "Null handling summary: %s",
            ", ".join([f"{col}={missing}({strategy})" for col, missing, strategy in summary]),
        )

    return df, count


def fix_data_types(df: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    fixes = 0
    date_patterns = r"\d{1,4}[-/]\d{1,2}[-/]\d{1,4}"

    for col in df.columns:
        if df[col].dtype == object:
            # Try numeric
            numeric = pd.to_numeric(df[col].astype(str).str.replace(",", ""), errors="coerce")
            if numeric.notna().sum() / len(df) > 0.8:
                df[col] = numeric
                fixes += 1
                continue
            # Try datetime
            sample = df[col].dropna().astype(str).head(20)
            if not sample.empty and sample.str.match(date_patterns).sum() >= max(1, int(len(sample) * 0.6)):
                try:
                    df[col] = pd.to_datetime(df[col], errors="coerce")
                    fixes += 1
                except Exception:
                    pass
    return df, fixes


def _preserve_acronyms(value: str) -> str:
    if not isinstance(value, str) or not value.strip():
        return value
    value = value.strip()
    if value.isupper() and len(value) <= 5:
        return value
    if value.isupper() and "." in value:
        return value
    if value.replace(" ", "").isupper() and len(value.replace(" ", "")) <= 6:
        return value
    if " " in value and value.lower() == value:
        return value.title()
    if value.islower() and "_" in value:
        return value.replace("_", " ").title()
    return value.title()


def normalize_text(df: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    count = 0
    for col in df.select_dtypes(include="object").columns:
        original = df[col].copy()
        df[col] = df[col].astype(str).map(_preserve_acronyms)
        df[col] = df[col].replace("Nan", np.nan)
        count += (df[col] != original).sum()
    return df, int(count)


def remove_outliers(df: pd.DataFrame) -> tuple[pd.DataFrame, int, list[dict[str, Any]]]:
    """Report outliers without dropping rows so KPI totals stay accurate."""
    numeric_cols = df.select_dtypes(include=[np.number]).columns
    before = len(df)
    report: list[dict[str, Any]] = []

    for col in numeric_cols:
        col_data = df[col].dropna()
        if len(col_data) < 10:
            continue
        q1, q3 = col_data.quantile(0.25), col_data.quantile(0.75)
        iqr = q3 - q1
        if pd.isna(iqr) or iqr == 0:
            continue
        lower, upper = q1 - 3 * iqr, q3 + 3 * iqr
        outlier_mask = (df[col].notna()) & ((df[col] < lower) | (df[col] > upper))
        if outlier_mask.any():
            report.append(
                {
                    "column": col,
                    "outlier_count": int(outlier_mask.sum()),
                    "lower_bound": float(lower),
                    "upper_bound": float(upper),
                }
            )

    audit_row_count_changes("remove_outliers", before, len(df), reason="Reported outliers without dropping rows")
    return df.reset_index(drop=True), 0, report


def add_derived_columns(df: pd.DataFrame) -> tuple[pd.DataFrame, list[str]]:
    """Create reusable time and profitability fields for analysis and drill-down."""
    created: list[str] = []

    datetime_cols = [col for col in df.columns if pd.api.types.is_datetime64_any_dtype(df[col])]
    primary_date = datetime_cols[0] if datetime_cols else None
    if primary_date:
        derived_time = {
            "year": df[primary_date].dt.year,
            "month": df[primary_date].dt.month_name(),
            "quarter": "Q" + df[primary_date].dt.quarter.astype(str),
            "week": df[primary_date].dt.isocalendar().week.astype("Int64").fillna(pd.NA),
        }
        for new_col, values in derived_time.items():
            if new_col not in df.columns:
                df[new_col] = values
                created.append(new_col)

    revenue_col = _find_best_column(df, REVENUE_PATTERNS, prefer_numeric=True)
    cost_col = _find_best_column(df, COST_PATTERNS, prefer_numeric=True, exclude=[revenue_col] if revenue_col else None)

    if revenue_col and cost_col and "profit" not in df.columns:
        df["profit"] = df[revenue_col] - df[cost_col]
        created.append("profit")

    if revenue_col and "profit" in df.columns and "profit_margin_pct" not in df.columns:
        denominator = df[revenue_col].replace(0, np.nan)
        df["profit_margin_pct"] = ((df["profit"] / denominator) * 100).fillna(0)
        created.append("profit_margin_pct")

    return df, created


def encode_categoricals(df: pd.DataFrame) -> pd.DataFrame:
    """Label-encode high-cardinality object columns if needed"""
    for col in df.select_dtypes(include="object").columns:
        if df[col].nunique() > 50:
            df[col] = df[col].astype("category").cat.codes
    return df


def get_ai_suggestions(df_info: str) -> str:
    if not OPENAI_API_KEY:
        return f"Set OPENAI_API_KEY to enable {settings.OPENAI_MODEL} cleaning recommendations."

    try:
        client = OpenAI(api_key=OPENAI_API_KEY)
        resp = client.chat.completions.create(
            model=settings.OPENAI_MODEL,
            messages=[
                {"role": "system", "content": "You are a senior data engineer. Provide concise, actionable data cleaning recommendations."},
                {"role": "user", "content": f"Analyze this dataset summary and suggest improvements:\n{df_info}\n\nProvide 3-5 specific recommendations."},
            ],
            max_tokens=400,
            temperature=0.3,
        )
        return resp.choices[0].message.content
    except Exception as e:
        logger.warning("AI suggestion generation unavailable: %s", e)
        return f"{settings.OPENAI_MODEL} suggestion unavailable: {e}"


async def clean_dataset(path: str, ext: str) -> Dict[str, Any]:
    df = load_dataframe(path, ext)
    rows_before = len(df)
    audit_row_count_changes("load_dataframe", rows_before, len(df), reason="Loaded source file")

    # Pipeline
    df = standardize_column_names(df)
    rows_before = len(df)
    columns_with_missing_before_cleaning = int(df.isnull().any().sum())
    missing_values_before_cleaning = int(df.isnull().sum().sum())

    df, dupes = remove_duplicates(df)
    df, nulls = fill_missing_values(df)
    df, types_fixed = fix_data_types(df)
    df, text_norm = normalize_text(df)
    df, outliers, outlier_report = remove_outliers(df)
    df, derived_columns = add_derived_columns(df)

    rows_after = len(df)
    audit_row_count_changes("clean_dataset_pipeline", rows_before, rows_after, reason="Completed cleaning pipeline")
    schema = detect_schema(df)
    dataset_domain = infer_dataset_domain(df, schema)
    data_model = build_data_model(df, schema, dataset_domain)

    # Build summary for AI
    df_info = f"""
Rows: {rows_before} → {rows_after}
Columns: {len(df.columns)}
Domain: {dataset_domain}
Dtypes: {df.dtypes.to_dict()}
Null counts after cleaning: {df.isnull().sum().to_dict()}
Sample values: {df.head(3).to_dict()}
"""
    ai_suggestion = get_ai_suggestions(df_info)

    validation_report = validate_dataset(df)
    summary = (
        f"Detected a {dataset_domain} dataset with {len(schema['numeric_columns'])} numeric measures, "
        f"{len(schema['categorical_columns'])} categorical dimensions, and {len(schema['date_columns'])} date fields. "
        f"Removed {dupes} duplicate rows, filled {nulls} null values using mean/median/mode strategies, "
        f"fixed {types_fixed} data type mismatches, normalized {text_norm} text entries to Title Case, "
        f"reported {len(outlier_report)} outlier checks without dropping rows, standardized {len(df.columns)} column names to snake_case"
        f" and created derived fields: {', '.join(derived_columns) if derived_columns else 'none'}."
    )

    preview_df = df.head(10).copy()
    for col in preview_df.columns:
        if pd.api.types.is_datetime64_any_dtype(preview_df[col]):
            preview_df[col] = preview_df[col].dt.strftime("%Y-%m-%d")
    preview_df = preview_df.replace({np.nan: None})

    return {
        "status": "success",
        "rows_before": rows_before,
        "rows_after": rows_after,
        "columns": len(df.columns),
        "column_names": list(df.columns),
        "cleaned_columns": list(df.columns),
        "derived_columns": derived_columns,
        "duplicates_removed": dupes,
        "nulls_filled": nulls,
        "columns_with_missing_before_cleaning": columns_with_missing_before_cleaning,
        "missing_values_before_cleaning": missing_values_before_cleaning,
        "types_fixed": types_fixed,
        "text_normalized": text_norm,
        "outliers_removed": outliers,
        "outlier_report": outlier_report,
        "validation_report": validation_report,
        "summary": summary,
        "ai_suggestion": ai_suggestion,
        "dataset_domain": dataset_domain,
        "schema": schema,
        "data_model": data_model,
        "preview": preview_df.to_dict(orient="records"),
        "dataframe": df,  # returned in memory for download
    }
