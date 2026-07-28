from __future__ import annotations

import logging
import re
from typing import Any, Dict, List

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)


def validate_dataset(df: pd.DataFrame) -> Dict[str, Any]:
    """Validate data quality and report business-rule issues without dropping rows."""
    if df.empty:
        return {
            "total_rows": 0,
            "total_columns": len(df.columns),
            "issues": [],
            "issue_count": 0,
            "quality_score": 100.0,
            "quality_level": "Excellent",
        }

    issues: List[Dict[str, Any]] = []
    for column in df.columns:
        series = df[column]
        if series.isna().sum() == 0:
            continue

        if "email" in column.lower():
            invalid = series.dropna().astype(str).str.contains(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", regex=True, na=False)
            if (~invalid).sum():
                issues.append({"rule": "invalid_email", "column": column, "count": int((~invalid).sum())})

        if "phone" in column.lower() or "mobile" in column.lower():
            invalid = series.dropna().astype(str).str.contains(r"^\+?[0-9\-()\s]{7,15}$", regex=True, na=False)
            if (~invalid).sum():
                issues.append({"rule": "invalid_phone", "column": column, "count": int((~invalid).sum())})

    for column in df.columns:
        lower = column.lower()
        if "quantity" in lower or "qty" in lower or "units" in lower:
            numeric = pd.to_numeric(df[column], errors="coerce")
            negatives = int((numeric < 0).sum())
            if negatives:
                issues.append({"rule": "negative_quantity", "column": column, "count": negatives})
        if "sales" in lower or "revenue" in lower or "amount" in lower or "price" in lower:
            numeric = pd.to_numeric(df[column], errors="coerce")
            negatives = int((numeric < 0).sum())
            if negatives:
                issues.append({"rule": "negative_value", "column": column, "count": negatives})
        if "profit" in lower:
            numeric = pd.to_numeric(df[column], errors="coerce")
            negatives = int((numeric < 0).sum())
            if negatives:
                issues.append({"rule": "invalid_profit", "column": column, "count": negatives})

    total_cells = df.size
    missing_cells = int(df.isna().sum().sum())
    duplicate_rows = int(df.duplicated().sum())
    missing_pct = (missing_cells / total_cells * 100) if total_cells else 0.0
    duplicate_pct = (duplicate_rows / len(df) * 100) if len(df) else 0.0
    quality_score = max(0.0, 100.0 - (missing_pct * 0.6 + duplicate_pct * 0.4))

    if quality_score >= 95:
        quality_level = "Excellent"
    elif quality_score >= 85:
        quality_level = "Good"
    elif quality_score >= 70:
        quality_level = "Fair"
    else:
        quality_level = "Poor"

    return {
        "total_rows": int(len(df)),
        "total_columns": int(len(df.columns)),
        "issues": issues,
        "issue_count": len(issues),
        "missing_values_pct": round(missing_pct, 2),
        "duplicate_rows_pct": round(duplicate_pct, 2),
        "quality_score": round(quality_score, 2),
        "quality_level": quality_level,
    }
