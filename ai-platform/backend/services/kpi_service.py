"""
KPI & Dashboard Intelligence Service
Generates dataset-specific schema insights, logical models, KPIs, time intelligence,
and frontend-ready dashboard metadata from the latest uploaded dataset.
"""

from __future__ import annotations

import logging
import math
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)

REVENUE_PATTERNS = ["revenue", "sales", "amount", "income", "turnover", "gmv", "value"]
PRICE_PATTERNS = ["unitprice", "price", "rate", "unit_cost"]
QUANTITY_PATTERNS = ["quantity", "qty", "units", "volume", "count"]
PROFIT_PATTERNS = ["profit", "margin", "net", "gross", "earnings", "ebitda"]
ORDER_PATTERNS = ["order", "transaction", "invoice", "purchase", "receipt"]
DATE_PATTERNS = ["date", "time", "period", "month", "year", "quarter"]
CUSTOMER_PATTERNS = ["customer", "client", "buyer", "account"]
PRODUCT_PATTERNS = ["product", "item", "sku", "service"]
REGION_PATTERNS = ["region", "country", "state", "city", "territory", "market"]
STATUS_PATTERNS = ["status", "stage", "state"]
CATEGORY_PATTERNS = ["category", "segment", "type", "class"]
EVENT_PATTERNS = ["event", "activity", "session", "interaction"]
COST_PATTERNS = ["cost", "expense", "spend", "budget", "cogs"]
DISCOUNT_PATTERNS = ["discount", "rebate", "coupon", "promo", "promotion", "discount_amount"]
NET_SALES_PATTERNS = ["net_sales", "net sales", "net_revenue", "net revenue"]
MARKETING_PATTERNS = ["campaign", "lead", "conversion", "click", "impression", "ctr", "cac", "roi"]
OPERATIONS_PATTERNS = ["inventory", "shipment", "delivery", "fulfillment", "downtime", "sla", "ticket", "resolution"]
HR_PATTERNS = ["employee", "staff", "department", "salary", "headcount"]
ID_NAME_PATTERNS = ["id", "code", "number", "uid", "uuid", "key", "ref", "reference"]
CURRENCY_NAME_PATTERNS = ["price", "cost", "revenue", "sales", "profit", "amount", "value", "fee", "charge", "spend", "expense", "budget", "income", "turnover", "gmv", "salary", "wage", "commission"]
PERCENTAGE_NAME_PATTERNS = ["pct", "%", "rate", "margin", "ratio", "percent", "conversion", "yield", "share"]
COUNT_NAME_PATTERNS = ["count", "qty", "quantity", "total", "num", "records", "transactions", "orders", "views"]
RATIO_NAME_PATTERNS = ["ratio", "per", "rate", "yield"]
DATE_PART_NAME_PATTERNS = ["month", "quarter", "week", "day", "year"]


def _normalize_column_name(column_name: str) -> str:
    return str(column_name or "").strip().lower().replace(" ", "_")


def _is_id_like_series(series: pd.Series) -> bool:
    if series.empty:
        return False
    unique_ratio = series.nunique(dropna=True) / max(len(series), 1)
    if unique_ratio >= 0.9:
        return True
    if pd.api.types.is_integer_dtype(series) and unique_ratio >= 0.8:
        return True
    return False


def _looks_like_percentage_series(series: pd.Series) -> bool:
    if series.empty or not pd.api.types.is_numeric_dtype(series):
        return False

    numeric = pd.to_numeric(series.astype(str).str.replace(",", ""), errors="coerce").dropna()
    if numeric.empty:
        return False

    if numeric.between(0, 1).all() and numeric.dtype.kind in "f":
        return True
    if numeric.between(0, 100).all() and (numeric % 1 != 0).sum() / len(numeric) >= 0.3:
        return True
    if numeric.between(0, 100).all() and numeric.nunique(dropna=True) <= 10 and numeric.mean() < 50:
        return True
    return False


def _has_related_total_measure(column_name: str, df: pd.DataFrame, schema: Dict[str, Any]) -> bool:
    lower = _normalize_column_name(column_name)
    if not lower:
        return False

    base_tokens = [token for token in ["unit", "price", "rate", "mrp", "cost", "amount", "value", "total"] if token in lower]
    if not base_tokens:
        return False

    for other in schema.get("numeric_columns", []):
        if other == column_name:
            continue
        other_lower = _normalize_column_name(other)
        if not any(token in other_lower for token in ["value", "amount", "total", "sales", "revenue", "income", "gmv", "net", "gross"]):
            continue
        if lower.endswith("_price") or lower.endswith("_rate") or lower.endswith("_mrp"):
            return True
        if lower.replace("unit_", "").replace("price", "").replace("rate", "") and (
            lower.replace("unit_", "").replace("price", "").replace("rate", "") in other_lower
            or other_lower.endswith(lower.replace("unit_", "").replace("price", "").replace("rate", ""))
        ):
            return True
    return False


def classify_measure_column(column_name: str, sample_values: Any) -> str:
    name = _normalize_column_name(column_name)
    values = pd.Series(sample_values).dropna()
    if values.empty:
        return "count"

    if any(token in name for token in PERCENTAGE_NAME_PATTERNS):
        return "percentage"

    if any(token in name for token in ["unit_price", "unitprice", "price", "rate", "mrp", "price_per", "cost_per"]):
        return "rate"

    if any(token in name for token in CURRENCY_NAME_PATTERNS):
        return "currency"

    if any(token in name for token in COUNT_NAME_PATTERNS):
        return "count"

    if any(token in name for token in ID_NAME_PATTERNS) and _is_id_like_series(values):
        return "id"

    try:
        numeric = pd.to_numeric(values.astype(str).str.replace(",", ""), errors="coerce")
    except Exception:
        numeric = pd.Series([pd.NA] * len(values))

    if numeric.notna().sum() == 0:
        return "count"

    numeric = numeric.dropna()
    unique_ratio = numeric.nunique(dropna=True) / max(len(numeric), 1)

    if any(token in name for token in DATE_PART_NAME_PATTERNS) and numeric.between(1, 365).all():
        return "count"

    if _looks_like_percentage_series(numeric):
        return "percentage"

    if any(token in name for token in ID_NAME_PATTERNS) and unique_ratio >= 0.75:
        return "id"

    if unique_ratio >= 0.95 and pd.api.types.is_string_dtype(values):
        return "id"

    if numeric.nunique(dropna=True) <= 5:
        return "ratio"

    if numeric.max() > 1000 or numeric.min() < 0:
        return "currency"

    if numeric.max() <= 100 and numeric.min() >= 0 and unique_ratio <= 0.5:
        return "ratio"

    return "currency"


def _find_best_column(
    df: pd.DataFrame,
    patterns: List[str],
    *,
    prefer_numeric: bool = False,
    prefer_datetime: bool = False,
    exclude: Optional[List[str]] = None,
) -> Optional[str]:
    exclude = set(exclude or [])
    best_col: Optional[str] = None
    best_score = -1

    for col in df.columns:
        if col in exclude:
            continue
        lower = col.lower()
        score = sum(2 for pattern in patterns if pattern in lower)
        if score == 0:
            continue

        series = df[col]
        if prefer_numeric and pd.api.types.is_numeric_dtype(series):
            score += 3
        if prefer_datetime and (
            pd.api.types.is_datetime64_any_dtype(series) or any(p in lower for p in DATE_PATTERNS)
        ):
            score += 3
        if series.nunique(dropna=True) <= max(1, len(series) // 2):
            score += 1

        if score > best_score:
            best_score = score
            best_col = col

    return best_col


def _looks_like_date_series(series: pd.Series) -> bool:
    if pd.api.types.is_datetime64_any_dtype(series):
        return True
    if pd.api.types.is_numeric_dtype(series):
        return False

    sample = series.dropna().astype(str).head(25)
    if sample.empty:
        return False

    pattern_hits = sample.str.contains(r"\d{1,4}[-/]\d{1,2}[-/]\d{1,4}|\d{1,2}[-/]\d{1,2}[-/]\d{2,4}", regex=True, na=False)
    if pattern_hits.mean() < 0.6:
        return False

    parsed = pd.to_datetime(sample, errors="coerce")
    return bool((parsed.notna().sum() / len(sample)) >= 0.6)


def _format_metric_value(value: Any, kind: str = "number") -> str:
    if value is None or (isinstance(value, (float, np.floating)) and pd.isna(value)):
        return "N/A"

    if kind == "text":
        return str(value)

    number = float(value)
    if kind == "currency":
        prefix = "-" if number < 0 else ""
        abs_number = abs(number)
        if abs_number >= 1_000_000:
            return f"{prefix}${abs_number / 1_000_000:.2f}M"
        if abs_number >= 1_000:
            return f"{prefix}${abs_number / 1_000:.1f}K"
        return f"{prefix}${abs_number:,.2f}"
    if kind == "percentage":
        return f"{number:.1f}%"
    if kind == "integer":
        return f"{int(round(number)):,}"
    if float(number).is_integer():
        return f"{int(number):,}"
    return f"{number:,.2f}"


def _safe_pct_change(previous: float, current: float) -> Optional[float]:
    if previous in (None, 0) or pd.isna(previous):
        return None
    return ((current - previous) / previous) * 100


def _format_change(change: Optional[float]) -> str:
    if change is None or pd.isna(change):
        return "N/A"
    return f"{change:+.1f}%"


def _resolve_measure_aggregation(value_col: Optional[str], df: pd.DataFrame) -> str:
    if not value_col or value_col not in df.columns:
        return "count"
    classification = classify_measure_column(value_col, df[value_col].dropna().head(50))
    if classification in {"percentage", "ratio"}:
        return "mean"
    return "sum"


def _is_year_like_series(series: pd.Series) -> bool:
    if series.empty:
        return False
    if pd.api.types.is_numeric_dtype(series):
        numeric = pd.to_numeric(series.astype(str).str.replace(",", ""), errors="coerce")
        if numeric.notna().sum() == 0:
            return False
        numeric = numeric.dropna()
        if numeric.empty:
            return False
        return bool((numeric.between(1900, 2100)).all() and numeric.nunique(dropna=True) <= 50)
    return False


def _column_semantics_match(column_name: str, series: pd.Series, label: str, schema: Dict[str, Any]) -> tuple[bool, str]:
    lower_name = _normalize_column_name(column_name)
    if not lower_name:
        return True, "Selected because this column is usable for a KPI."

    if column_name in schema.get("id_columns", []) or any(token in lower_name for token in ID_NAME_PATTERNS) or any(token in lower_name for token in DATE_PART_NAME_PATTERNS):
        if "total" in label.lower() or "$" in label or "sum" in label.lower() or "currency" in label.lower():
            return False, "Shown as a range because this column is an identifier or date part, not a monetary sum."

    if _is_year_like_series(series):
        if "total" in label.lower() or "$" in label or "sum" in label.lower() or "currency" in label.lower():
            return False, "Shown as a range because this column represents years, not a monetary sum."

    if any(token in lower_name for token in ["year", "week", "month", "quarter", "day"]) and not any(token in lower_name for token in ["price", "cost", "revenue", "sales", "amount", "value", "profit"]):
        if "total" in label.lower() or "$" in label or "sum" in label.lower() or "currency" in label.lower():
            return False, "Shown as a range because this column is a time dimension, not a monetary sum."

    if pd.api.types.is_numeric_dtype(series):
        if any(token in lower_name for token in ["id", "code", "number", "reference", "key", "uid", "uuid"]) and not any(token in lower_name for token in ["amount", "price", "cost", "revenue", "sales", "profit", "value"]):
            if "total" in label.lower() or "$" in label or "sum" in label.lower() or "currency" in label.lower():
                return False, "Shown as a range because this column is an identifier, not a monetary measure."

    if any(token in lower_name for token in ["profit", "revenue", "sales", "amount", "value", "income", "gmv", "cost", "expense", "spend", "budget", "salary", "wage", "commission"]):
        if "total" in label.lower() or "$" in label or "sum" in label.lower() or "currency" in label.lower():
            return True, "Selected because this column represents a monetary or value-based measure."

    return True, "Selected because this column is a usable numeric measure."


def _find_primary_key_column(df: pd.DataFrame, schema: Optional[Dict[str, Any]] = None) -> Optional[str]:
    schema = schema or detect_schema(df)
    candidates = []
    for col in df.columns:
        lower = col.lower()
        unique_ratio = df[col].nunique(dropna=True) / max(len(df), 1)
        duplicate_count = int(len(df) - df[col].nunique(dropna=True))
        primary_score = unique_ratio

        if any(token in lower for token in ID_NAME_PATTERNS):
            primary_score += 0.35
            if duplicate_count == 0:
                primary_score += 0.25
            else:
                primary_score -= 0.15
        if col in schema.get("id_columns", []):
            primary_score += 0.2
        if pd.api.types.is_integer_dtype(df[col]) or pd.api.types.is_string_dtype(df[col]):
            primary_score += 0.05

        candidates.append((primary_score, duplicate_count, unique_ratio, col))

    candidates.sort(key=lambda item: (item[0], -item[1], item[2]), reverse=True)
    for _, duplicate_count, unique_ratio, col in candidates:
        if unique_ratio >= 0.9 and duplicate_count == 0 and col not in schema.get("date_columns", []):
            return col
    for _, _, unique_ratio, col in candidates:
        if unique_ratio >= 0.9 and col not in schema.get("date_columns", []):
            return col
    return candidates[0][3] if candidates else None


def _find_order_column(df: pd.DataFrame) -> Optional[str]:
    return _find_best_column(df, ORDER_PATTERNS)


def _find_dollar_profit_column(df: pd.DataFrame, exclude: Optional[List[str]] = None) -> Optional[str]:
    exclude = set(exclude or [])
    numeric_profit_candidates = [
        col for col in df.columns
        if col not in exclude
        and any(token in col.lower() for token in ["profit", "net_profit", "gross_profit", "profit_amount", "profit_dollar"])
        and not any(token in col.lower() for token in ["pct", "%", "margin", "ratio"])
        and pd.api.types.is_numeric_dtype(df[col])
    ]
    if numeric_profit_candidates:
        return sorted(numeric_profit_candidates, key=lambda c: ("profit" not in c.lower(), c.lower()))[0]
    return None


def _find_net_sales_column(df: pd.DataFrame) -> Optional[str]:
    candidates = [
        col for col in df.columns
        if any(pattern in col.lower() for pattern in NET_SALES_PATTERNS)
        and pd.api.types.is_numeric_dtype(df[col])
    ]
    return candidates[0] if candidates else None


def _find_discount_column(df: pd.DataFrame) -> Optional[str]:
    candidates = [
        col for col in df.columns
        if any(pattern in col.lower() for pattern in DISCOUNT_PATTERNS)
        and pd.api.types.is_numeric_dtype(df[col])
    ]
    return candidates[0] if candidates else None


def _aggregate_dimension(
    df: pd.DataFrame,
    dimension_col: str,
    value_col: Optional[str] = None,
    *,
    agg: str = "sum",
    limit: int = 8,
) -> List[Dict[str, Any]]:
    subset = df[[dimension_col] + ([value_col] if value_col else [])].copy()
    subset = subset.dropna(subset=[dimension_col])
    if subset.empty:
        return []

    if value_col and value_col in subset.columns and pd.api.types.is_numeric_dtype(subset[value_col]):
        effective_agg = agg if agg != "sum" else _resolve_measure_aggregation(value_col, subset)
        grouped = getattr(subset.groupby(dimension_col)[value_col], effective_agg)().sort_values(ascending=False).head(limit)
    else:
        grouped = subset[dimension_col].value_counts().head(limit)

    return [
        {"name": str(name), "value": float(value) if isinstance(value, (int, float, np.number)) else value}
        for name, value in grouped.items()
    ]


def _build_time_series(
    df: pd.DataFrame,
    date_col: str,
    value_col: Optional[str] = None,
    *,
    limit: int = 12,
) -> List[Dict[str, Any]]:
    selected_cols = [date_col] + ([value_col] if value_col and value_col != date_col else [])
    subset = df[selected_cols].copy()
    subset[date_col] = pd.to_datetime(subset[date_col], errors="coerce")
    subset = subset.dropna(subset=[date_col])
    if subset.empty:
        return []

    if value_col and value_col in subset.columns and pd.api.types.is_numeric_dtype(subset[value_col]):
        effective_agg = _resolve_measure_aggregation(value_col, subset)
        series = getattr(subset.set_index(date_col).resample("ME")[value_col], effective_agg)().tail(limit)
    else:
        series = subset.set_index(date_col).resample("ME").size().tail(limit)

    return [
        {"name": idx.strftime("%b %Y"), "value": float(val) if not pd.isna(val) else 0.0}
        for idx, val in series.items()
    ]


def validate_and_prepare_dates(df: pd.DataFrame, date_columns: List[str]) -> Dict[str, Any]:
    validation: Dict[str, Any] = {"parsed_columns": [], "failed_rows": {}, "warnings": []}
    for col in date_columns:
        if col not in df.columns:
            continue
        original = df[col]
        parsed = pd.to_datetime(original, errors="coerce")
        failed = int(parsed.isna().sum())
        if failed:
            validation["failed_rows"][col] = {
                "count": failed,
                "sample_values": [str(v) for v in original.dropna().astype(str).head(5).tolist()],
            }
            validation["warnings"].append(f"{col}: {failed} rows could not be parsed as dates")
        if parsed.notna().any():
            df[col] = parsed
            validation["parsed_columns"].append(col)
    return validation


def detect_schema(df: pd.DataFrame) -> Dict[str, Any]:
    columns_meta: List[Dict[str, Any]] = []
    numeric_columns: List[str] = []
    categorical_columns: List[str] = []
    date_columns: List[str] = []
    id_columns: List[str] = []

    for col in df.columns:
        series = df[col]
        role = "dimension"
        lower = col.lower()
        unique_count = int(series.nunique(dropna=True))
        unique_ratio = unique_count / max(len(df), 1)

        if pd.api.types.is_datetime64_any_dtype(series):
            role = "date"
            date_columns.append(col)
        elif _looks_like_date_series(series):
            if any(token in lower for token in ["date", "timestamp", "datetime", "time"]):
                role = "date"
                date_columns.append(col)
            elif not any(token in lower for token in DATE_PART_NAME_PATTERNS):
                role = "date"
                date_columns.append(col)
            else:
                # month/quarter/week/year may be derived date parts, keep as dimension
                role = "dimension"
                categorical_columns.append(col)
        elif any(tag in lower for tag in ["date", "timestamp", "datetime", "time"]):
            role = "date"
            date_columns.append(col)
        elif pd.api.types.is_numeric_dtype(series):
            if any(token in lower for token in ID_NAME_PATTERNS) and unique_ratio > 0.6:
                role = "identifier"
                id_columns.append(col)
            else:
                role = "measure"
                numeric_columns.append(col)
        else:
            if any(tag in lower for tag in ["id", "code", "number", "no"]) and unique_ratio > 0.6:
                role = "identifier"
                id_columns.append(col)
            else:
                categorical_columns.append(col)

        columns_meta.append(
            {
                "name": col,
                "dtype": str(series.dtype),
                "role": role,
                "non_null": int(series.notna().sum()),
                "missing": int(series.isna().sum()),
                "unique_values": unique_count,
            }
        )

    return {
        "columns": columns_meta,
        "date_columns": date_columns,
        "categorical_columns": categorical_columns,
        "numeric_columns": numeric_columns,
        "id_columns": id_columns,
        "missing_values": {col: int(df[col].isna().sum()) for col in df.columns if int(df[col].isna().sum()) > 0},
    }


def infer_dataset_domain(df: pd.DataFrame, schema: Optional[Dict[str, Any]] = None) -> str:
    columns = [col.lower() for col in df.columns]

    def score(patterns: List[str]) -> int:
        return sum(1 for col in columns for pattern in patterns if pattern in col)

    scores = {
        "sales": score(REVENUE_PATTERNS + ORDER_PATTERNS + CUSTOMER_PATTERNS + PRODUCT_PATTERNS + REGION_PATTERNS + QUANTITY_PATTERNS),
        "finance": score(PROFIT_PATTERNS + COST_PATTERNS + ["budget", "balance", "ledger", "expense"]),
        "marketing": score(MARKETING_PATTERNS + ["campaign", "channel", "lead_source", "spend"]),
        "operations": score(OPERATIONS_PATTERNS + STATUS_PATTERNS + ["warehouse", "dispatch", "sla"]),
        "events": score(EVENT_PATTERNS + STATUS_PATTERNS + CATEGORY_PATTERNS + ["transaction"]),
        "hr": score(HR_PATTERNS + ["employee", "salary", "department", "manager"]),
    }

    best_domain = max(scores, key=scores.get)
    return best_domain if scores[best_domain] >= 2 else "generic"


def build_data_model(df: pd.DataFrame, schema: Dict[str, Any], domain: Optional[str] = None) -> Dict[str, Any]:
    domain = domain or infer_dataset_domain(df, schema)
    fact_table = f"fact_{domain}"

    dimensions = []
    for col in schema["categorical_columns"][:6] + schema["date_columns"][:2]:
        dimensions.append(
            {
                "name": f"dim_{col}",
                "source_column": col,
                "cardinality": int(df[col].nunique(dropna=True)),
                "type": "date" if col in schema["date_columns"] else "dimension",
            }
        )

    relationships = [
        {
            "from": fact_table,
            "to": dim["name"],
            "on": dim["source_column"],
            "relationship": "many-to-one",
        }
        for dim in dimensions
    ]

    return {
        "domain": domain,
        "fact_table": {
            "name": fact_table,
            "grain": "One record per uploaded row after cleaning",
            "measures": schema["numeric_columns"],
            "keys": schema["id_columns"],
            "time_dimensions": schema["date_columns"],
        },
        "dimensions": dimensions,
        "relationships": relationships,
    }


def compute_time_intelligence(
    df: pd.DataFrame,
    date_col: Optional[str],
    value_col: Optional[str],
    *,
    kind: str = "currency",
) -> List[Dict[str, Any]]:
    if not date_col:
        return [
            {"label": "MTD", "value": "N/A", "formula": "No date column detected", "change": "N/A"},
            {"label": "YTD", "value": "N/A", "formula": "No date column detected", "change": "N/A"},
            {"label": "QoQ Growth", "value": "N/A", "formula": "No date column detected", "change": "N/A"},
            {"label": "YoY Growth", "value": "N/A", "formula": "No date column detected", "change": "N/A"},
        ]

    selected_cols = [date_col] + ([value_col] if value_col and value_col in df.columns and value_col != date_col else [])
    working = df[selected_cols].copy()
    working[date_col] = pd.to_datetime(working[date_col], errors="coerce")
    working = working.dropna(subset=[date_col])
    if working.empty:
        return [
            {"label": "MTD", "value": "N/A", "formula": f"No valid timestamps in `{date_col}`", "change": "N/A"},
            {"label": "YTD", "value": "N/A", "formula": f"No valid timestamps in `{date_col}`", "change": "N/A"},
            {"label": "QoQ Growth", "value": "N/A", "formula": f"No valid timestamps in `{date_col}`", "change": "N/A"},
            {"label": "YoY Growth", "value": "N/A", "formula": f"No valid timestamps in `{date_col}`", "change": "N/A"},
        ]

    measure_col = value_col if value_col and value_col in working.columns and pd.api.types.is_numeric_dtype(working[value_col]) else None
    if not measure_col:
        working["__count__"] = 1
        measure_col = "__count__"
        kind = "integer"

    monthly = working.set_index(date_col).resample("ME")[measure_col].sum()
    quarterly = working.set_index(date_col).resample("QE")[measure_col].sum()
    yearly = working.set_index(date_col).resample("YE")[measure_col].sum()

    latest_date = working[date_col].max()
    mtd = monthly.iloc[-1] if len(monthly) else 0
    prev_month = monthly.iloc[-2] if len(monthly) > 1 else None
    current_year = int(latest_date.year)
    ytd = working.loc[working[date_col].dt.year == current_year, measure_col].sum()
    prev_ytd = working.loc[working[date_col].dt.year == current_year - 1, measure_col].sum()
    qoq = _safe_pct_change(quarterly.iloc[-2], quarterly.iloc[-1]) if len(quarterly) > 1 else None
    yoy = _safe_pct_change(yearly.iloc[-2], yearly.iloc[-1]) if len(yearly) > 1 else None

    return [
        {
            "label": "MTD",
            "value": _format_metric_value(mtd, kind),
            "raw": float(mtd) if not pd.isna(mtd) else 0,
            "formula": f"{measure_col} aggregated for the latest month in `{date_col}`",
            "change": _format_change(_safe_pct_change(prev_month, mtd)),
        },
        {
            "label": "YTD",
            "value": _format_metric_value(ytd, kind),
            "raw": float(ytd) if not pd.isna(ytd) else 0,
            "formula": f"{measure_col} aggregated for year {current_year}",
            "change": _format_change(_safe_pct_change(prev_ytd, ytd)),
        },
        {
            "label": "QoQ Growth",
            "value": _format_metric_value(qoq or 0, "percentage") if qoq is not None else "N/A",
            "raw": float(qoq) if qoq is not None else None,
            "formula": f"((Current Quarter - Previous Quarter) / Previous Quarter) * 100 using `{measure_col}`",
            "change": _format_change(qoq),
        },
        {
            "label": "YoY Growth",
            "value": _format_metric_value(yoy or 0, "percentage") if yoy is not None else "N/A",
            "raw": float(yoy) if yoy is not None else None,
            "formula": f"((Current Year - Previous Year) / Previous Year) * 100 using `{measure_col}`",
            "change": _format_change(yoy),
        },
    ]


def build_dataset_summary(df: pd.DataFrame, schema: Dict[str, Any], domain: str) -> Dict[str, Any]:
    numeric_stats: List[Dict[str, Any]] = []
    for col in schema["numeric_columns"][:8]:
        stats = df[col].describe().fillna(0)
        numeric_stats.append(
            {
                "column": col,
                "min": float(stats.get("min", 0)),
                "max": float(stats.get("max", 0)),
                "mean": float(stats.get("mean", 0)),
                "median": float(df[col].median()) if not df[col].empty else 0.0,
            }
        )

    missing_values: List[Dict[str, Any]] = []
    for col in df.columns:
        missing_count = int(df[col].isna().sum())
        if missing_count > 0:
            missing_values.append(
                {
                    "column": col,
                    "missing_count": missing_count,
                    "pct_missing": round((missing_count / len(df)) * 100, 2) if len(df) else 0.0,
                }
            )

    return {
        "dataset_type": domain,
        "total_rows": int(len(df)),
        "total_columns": int(len(df.columns)),
        "date_columns": schema["date_columns"],
        "dimensions": schema["categorical_columns"],
        "measures": schema["numeric_columns"],
        "missing_values": missing_values,
        "duplicate_rows_remaining": int(df.duplicated().sum()),
        "summary_statistics": numeric_stats,
    }


def audit_row_count_changes(label: str, before: int, after: int, reason: Optional[str] = None) -> Dict[str, Any]:
    change = after - before
    if change != 0 and not reason:
        logger.warning("Row count changed unexpectedly during %s: %s -> %s (no explicit reason)", label, before, after)
    elif change != 0 and reason:
        logger.info("Row count changed during %s: %s -> %s (%s)", label, before, after, reason)
    return {"label": label, "before": before, "after": after, "change": change, "reason": reason}


def validate_kpi_reconciliation(primary_measure_col: Optional[str], df: pd.DataFrame, displayed_value: Any) -> Dict[str, Any]:
    if not primary_measure_col or primary_measure_col not in df.columns:
        return {"valid": True, "reconciled": True, "message": "No primary measure column to validate"}
    try:
        recomputed = float(pd.to_numeric(df[primary_measure_col], errors="coerce").sum())
    except Exception as exc:
        return {"valid": False, "reconciled": False, "message": f"Could not recompute KPI total: {exc}"}

    parsed_display = None
    try:
        parsed_display = float(displayed_value)
    except Exception:
        parsed_display = None

    valid = parsed_display is not None and math.isclose(parsed_display, recomputed, rel_tol=1e-9, abs_tol=1e-6)
    return {
        "valid": valid,
        "reconciled": valid,
        "expected": recomputed,
        "displayed": parsed_display,
        "message": "KPI total reconciles with source data" if valid else "KPI total mismatch detected",
    }


def generate_insights(
    df: pd.DataFrame,
    schema: Dict[str, Any],
    domain: str,
    kpis: List[Dict[str, Any]],
    charts: List[Dict[str, Any]],
) -> List[str]:
    insights: List[str] = []
    value_col = _find_best_column(df, REVENUE_PATTERNS, prefer_numeric=True) or _find_best_column(df, COST_PATTERNS, prefer_numeric=True)
    date_col = schema["date_columns"][0] if schema["date_columns"] else None
    top_dim = _find_best_column(df, PRODUCT_PATTERNS + CUSTOMER_PATTERNS + REGION_PATTERNS + CATEGORY_PATTERNS)
    status_col = _find_best_column(df, STATUS_PATTERNS)

    insights.append(
        f"Detected a {domain} dataset with {len(df):,} records, {len(schema['numeric_columns'])} measures, and {len(schema['categorical_columns'])} dimensions."
    )

    if date_col and value_col:
        trend = _build_time_series(df, date_col, value_col, limit=2)
        if len(trend) == 2:
            direction = "increased" if trend[-1]["value"] >= trend[0]["value"] else "decreased"
            insights.append(
                f"{value_col.replace('_', ' ').title()} {direction} from {trend[0]['name']} to {trend[-1]['name']} ({trend[0]['value']:,.2f} → {trend[-1]['value']:,.2f})."
            )

    if top_dim and value_col and pd.api.types.is_numeric_dtype(df[value_col]):
        grouped = df.dropna(subset=[top_dim]).groupby(top_dim)[value_col].sum().sort_values(ascending=False)
        if not grouped.empty:
            top_list = ", ".join(map(str, grouped.head(5).index.tolist()))
            bottom_list = ", ".join(map(str, grouped.tail(5).index.tolist()))
            insights.append(f"Top performers by {top_dim.replace('_', ' ')}: {top_list}.")
            insights.append(f"Bottom performers by {top_dim.replace('_', ' ')}: {bottom_list}.")

    if status_col:
        dist = _aggregate_dimension(df, status_col, None, limit=5)
        if dist:
            leader = dist[0]
            share = (leader["value"] / max(len(df), 1)) * 100
            label = status_col.replace("_", " ").title()
            insights.append(
                f"{label} is dominated by '{leader['name']}' at {share:.1f}% of records, indicating the current operational mix."
            )

    if value_col and pd.api.types.is_numeric_dtype(df[value_col]):
        threshold = float(df[value_col].mean() + 2 * df[value_col].std()) if len(df[value_col]) > 1 else None
        if threshold is not None:
            anomalies = int((df[value_col] > threshold).sum())
            insights.append(
                f"Anomaly scan found {anomalies} unusually high {value_col.replace('_', ' ')} records above the 2σ threshold."
            )

    if charts:
        insights.append(
            f"Dashboard includes {len(charts)} interactive visuals with drill-down ready filters for {', '.join(schema['date_columns'][:1] + schema['categorical_columns'][:2])}."
        )

    return insights[:6]


def _find_weighted_percentage_pair(df: pd.DataFrame, pct_col: str, currency_cols: List[str]) -> Optional[Dict[str, str]]:
    pct_name = pct_col.lower()
    numerator_candidates = [col for col in currency_cols if any(token in col.lower() for token in PROFIT_PATTERNS + ["discount", "fee", "charge", "spend", "expense"])]
    denominator_candidates = [col for col in currency_cols if any(token in col.lower() for token in REVENUE_PATTERNS + ["total", "sales", "revenue", "amount", "value", "budget"])]

    if "margin" in pct_name and numerator_candidates and denominator_candidates:
        return {"numerator": numerator_candidates[0], "denominator": denominator_candidates[0]}
    if "discount" in pct_name and denominator_candidates:
        numerator = next((col for col in currency_cols if "discount" in col.lower()), None)
        if numerator:
            return {"numerator": numerator, "denominator": denominator_candidates[0]}
    if "rate" in pct_name and denominator_candidates and len(denominator_candidates) == 1:
        return {"numerator": denominator_candidates[0], "denominator": denominator_candidates[0]}
    return None


def _find_primary_key_column(df: pd.DataFrame, schema: Optional[Dict[str, Any]] = None) -> Optional[str]:
    schema = schema or detect_schema(df)
    candidates = []
    for col in df.columns:
        lower = col.lower()
        unique_ratio = df[col].nunique(dropna=True) / max(len(df), 1)
        duplicate_count = int(len(df) - df[col].nunique(dropna=True))
        primary_score = unique_ratio

        if any(token in lower for token in ID_NAME_PATTERNS):
            primary_score += 0.35
            if duplicate_count == 0:
                primary_score += 0.25
            else:
                primary_score -= 0.15
        if col in schema.get("id_columns", []):
            primary_score += 0.2
        if pd.api.types.is_integer_dtype(df[col]) or pd.api.types.is_string_dtype(df[col]):
            primary_score += 0.05

        candidates.append((primary_score, duplicate_count, unique_ratio, col))

    candidates.sort(key=lambda item: (item[0], -item[1], item[2]), reverse=True)
    for _, duplicate_count, unique_ratio, col in candidates:
        if unique_ratio >= 0.9 and duplicate_count == 0 and col not in schema.get("date_columns", []):
            return col
    for _, _, unique_ratio, col in candidates:
        if unique_ratio >= 0.9 and col not in schema.get("date_columns", []):
            return col
    return candidates[0][3] if candidates else None


def generate_kpis(
    df: pd.DataFrame,
    schema: Optional[Dict[str, Any]] = None,
    domain: Optional[str] = None,
) -> List[Dict[str, Any]]:
    if df.empty:
        return []

    schema = schema or detect_schema(df)
    domain = domain or infer_dataset_domain(df, schema)

    primary_key_col = _find_primary_key_column(df, schema)
    transaction_count = int(df[primary_key_col].nunique(dropna=True)) if primary_key_col else len(df)
    customer_col = _find_best_column(df, CUSTOMER_PATTERNS + ["retailer", "store", "entity", "account", "buyer", "client"])
    product_col = _find_best_column(df, PRODUCT_PATTERNS)
    region_col = _find_best_column(df, REGION_PATTERNS)
    status_col = _find_best_column(df, STATUS_PATTERNS)
    category_col = _find_best_column(df, CATEGORY_PATTERNS)
    campaign_col = _find_best_column(df, MARKETING_PATTERNS)
    revenue_col = _find_best_column(df, REVENUE_PATTERNS, prefer_numeric=True)
    cost_col = _find_best_column(df, COST_PATTERNS, prefer_numeric=True)

    column_classification = {
        col: classify_measure_column(col, df[col].dropna().head(100))
        for col in schema["numeric_columns"]
    }
    currency_cols = [col for col, cls in column_classification.items() if cls == "currency"]
    percentage_cols = [col for col, cls in column_classification.items() if cls == "percentage"]
    count_cols = [col for col, cls in column_classification.items() if cls == "count"]
    rate_cols = [col for col, cls in column_classification.items() if cls == "rate"]

    if not currency_cols and schema["numeric_columns"]:
        currency_cols = [schema["numeric_columns"][0]]

    if not percentage_cols and schema["numeric_columns"]:
        potential_pct = [col for col in schema["numeric_columns"] if any(token in col.lower() for token in PERCENTAGE_NAME_PATTERNS)]
        percentage_cols = potential_pct[:1]

    primary_measure_col = None
    for col in currency_cols:
        if col == primary_key_col:
            continue
        if pd.api.types.is_numeric_dtype(df[col]):
            primary_measure_col = col
            break

    if not primary_measure_col:
        for col in schema["numeric_columns"]:
            if col == primary_key_col:
                continue
            if pd.api.types.is_numeric_dtype(df[col]):
                primary_measure_col = col
                break

    kpis: List[Dict[str, Any]] = []

    def add_kpi(name: str, raw: Any, *, kind: str, formula: str, change: Optional[float] = None, icon: str = "BarChart3", color: str = "cyan", confidence: Optional[str] = None, reason: Optional[str] = None, measure_column: Optional[str] = None, aggregation: Optional[str] = None):
        item = {
            "name": name,
            "label": name,
            "value": _format_metric_value(raw, kind),
            "raw": raw,
            "formula": formula,
            "change": _format_change(change),
            "icon": icon,
            "color": color,
        }
        if confidence:
            item["confidence"] = confidence
        if reason:
            item["reason"] = reason
        # Attach measure metadata so explain endpoints can compute correct breakdowns
        item["measure_column"] = measure_column
        item["aggregation"] = aggregation
        kpis.append(item)

    def inspect_percentage(raw: float) -> Optional[str]:
        if raw is None or pd.isna(raw):
            return None
        if raw < 0.5 or raw > 95:
            return "low"
        return "high"

    def build_currency_kpis(cols: List[str], limit: int = 3):
        sorted_cols = sorted(cols, key=lambda col: float(pd.to_numeric(df[col], errors="coerce").sum() if pd.api.types.is_numeric_dtype(df[col]) else 0), reverse=True)
        for col in sorted_cols[:limit]:
            if not pd.api.types.is_numeric_dtype(df[col]):
                continue
            total = float(pd.to_numeric(df[col], errors="coerce").sum())
            is_valid, reason = _column_semantics_match(col, df[col], f"Total {col.replace('_', ' ').title()}", schema)
            if not is_valid:
                continue
            add_kpi(
                f"Total {col.replace('_', ' ').title()}",
                total,
                kind="currency",
                formula=f"SUM({col})",
                icon="DollarSign",
                color="cyan",
                reason=reason,
                measure_column=col,
                aggregation="sum",
            )

    def build_percentage_kpis(cols: List[str]):
        for col in cols:
            if not pd.api.types.is_numeric_dtype(df[col]):
                continue
            weighted = _find_weighted_percentage_pair(df, col, currency_cols)
            if weighted and weighted["numerator"] in df.columns and weighted["denominator"] in df.columns:
                numerator = float(pd.to_numeric(df[weighted["numerator"]], errors="coerce").sum())
                denominator = float(pd.to_numeric(df[weighted["denominator"]], errors="coerce").sum())
                pct = (numerator / denominator * 100) if denominator else 0.0
                add_kpi(
                    f"{col.replace('_', ' ').title()}",
                    pct,
                    kind="percentage",
                    formula=f"SUM({weighted['numerator']}) / SUM({weighted['denominator']}) * 100",
                    icon="Target",
                    color="emerald",
                    confidence=inspect_percentage(pct),
                    reason="Selected because this ratio compares two value-based measures.",
                    measure_column=weighted.get("numerator"),
                    aggregation="sum",
                )
            else:
                avg_pct = float(pd.to_numeric(df[col], errors="coerce").mean())
                add_kpi(
                    f"Average {col.replace('_', ' ').title()}",
                    avg_pct,
                    kind="percentage",
                    formula=f"AVG({col})",
                    icon="Target",
                    color="purple",
                    confidence=inspect_percentage(avg_pct),
                    reason="Selected because this percentage-like measure is averaged across the dataset.",
                    measure_column=col,
                    aggregation="mean",
                )

    add_kpi(
        "Total Records / Transactions",
        transaction_count,
        kind="integer",
        formula=f"DISTINCTCOUNT({primary_key_col})" if primary_key_col else "COUNTROWS(dataset)",
        icon="Database",
        color="blue",
        reason="Selected because this reflects the overall record count in the dataset.",
        measure_column=None,
        aggregation="count",
    )

    build_currency_kpis([col for col in currency_cols if col not in rate_cols])
    build_percentage_kpis(percentage_cols)

    if revenue_col and cost_col and revenue_col != cost_col:
        revenue_total = float(pd.to_numeric(df[revenue_col], errors="coerce").sum())
        cost_total = float(pd.to_numeric(df[cost_col], errors="coerce").sum())
        if pd.notna(revenue_total) and pd.notna(cost_total):
            profit_total = revenue_total - cost_total
            is_valid, reason = _column_semantics_match(cost_col, df[cost_col], "Total Cost", schema)
            if is_valid:
                add_kpi(
                    "Total Profit",
                    profit_total,
                    kind="currency",
                    formula=f"SUM({revenue_col}) - SUM({cost_col})",
                    icon="DollarSign",
                    color="amber",
                    reason=reason,
                    measure_column=revenue_col,
                    aggregation="sum",
                )

    for rate_col in rate_cols:
        if not pd.api.types.is_numeric_dtype(df[rate_col]):
            continue
        if _has_related_total_measure(rate_col, df, schema):
            continue
        avg_rate = float(pd.to_numeric(df[rate_col], errors="coerce").mean())
        add_kpi(
            f"Average {rate_col.replace('_', ' ').title()}",
            avg_rate,
            kind="currency",
            formula=f"AVG({rate_col})",
            icon="Target",
            color="purple",
            measure_column=rate_col,
            aggregation="mean",
        )

    if count_cols:
        quantity_col = next((col for col in count_cols if any(token in col.lower() for token in QUANTITY_PATTERNS)), count_cols[0])
        quantity_total = float(pd.to_numeric(df[quantity_col], errors="coerce").sum())
        is_valid, reason = _column_semantics_match(quantity_col, df[quantity_col], "Total Units / Quantity Sold", schema)
        if is_valid:
            add_kpi(
                "Total Units / Quantity Sold",
                quantity_total,
                kind="integer",
                formula=f"SUM({quantity_col})",
                icon="ShoppingCart",
                color="blue",
                reason=reason,
                measure_column=quantity_col,
                aggregation="sum",
            )

    if primary_measure_col and schema["numeric_columns"]:
        primary_measure_total = float(pd.to_numeric(df[primary_measure_col], errors="coerce").sum())
        if primary_measure_total:
            avg_transaction = primary_measure_total / max(transaction_count, 1)
            is_valid, reason = _column_semantics_match(primary_measure_col, df[primary_measure_col], "Average Value per Transaction", schema)
            add_kpi(
                "Average Value per Transaction",
                avg_transaction,
                kind="currency" if classify_measure_column(primary_measure_col, df[primary_measure_col].dropna().head(100)) == "currency" else "number",
                formula=f"SUM({primary_measure_col}) / DISTINCTCOUNT({primary_key_col})" if primary_key_col else f"SUM({primary_measure_col}) / {len(df)}",
                icon="TrendingUp",
                color="purple",
                reason=reason if is_valid else "Shown as a range because this column is not a suitable monetary measure.",
                measure_column=primary_measure_col,
                aggregation="mean",
            )

    if customer_col:
        add_kpi(
            "Unique Customers / Entities",
            int(df[customer_col].nunique(dropna=True)),
            kind="integer",
            formula=f"DISTINCTCOUNT({customer_col})",
            icon="ShoppingCart",
            color="blue",
            reason="Selected because this captures the number of distinct entities in the dataset.",
            measure_column=None,
            aggregation="count",
        )

    if primary_measure_col and pd.api.types.is_numeric_dtype(df[primary_measure_col]):
        discount_col = next((col for col in schema["numeric_columns"] if any(token in col.lower() for token in DISCOUNT_PATTERNS) and pd.api.types.is_numeric_dtype(df[col])), None)
        if discount_col:
            discount_total = float(pd.to_numeric(df[discount_col], errors="coerce").sum())
            is_valid, reason = _column_semantics_match(discount_col, df[discount_col], "Total Discount Given", schema)
            if is_valid:
                add_kpi(
                    "Total Discount Given",
                    discount_total,
                    kind="currency",
                    formula=f"SUM({discount_col})",
                    icon="DollarSign",
                    color="emerald",
                    reason=reason,
                    measure_column=discount_col,
                    aggregation="sum",
                )
            primary_total = float(pd.to_numeric(df[primary_measure_col], errors="coerce").sum())
            if primary_total:
                add_kpi(
                    "Discount as % of Primary Measure",
                    (discount_total / primary_total * 100) if primary_total else 0.0,
                    kind="percentage",
                    formula=f"SUM({discount_col}) / SUM({primary_measure_col}) * 100",
                    icon="Target",
                    color="emerald",
                    measure_column=discount_col,
                    aggregation="sum",
                )

        discount_rate_col = next((col for col in percentage_cols if any(token in col.lower() for token in DISCOUNT_PATTERNS + ["rebate", "coupon", "promo"])) , None)
        if discount_rate_col:
            add_kpi(
                "Average Discount Rate",
                float(pd.to_numeric(df[discount_rate_col], errors="coerce").mean()),
                kind="percentage",
                formula=f"AVG({discount_rate_col})",
                icon="Target",
                color="purple",
                measure_column=discount_rate_col,
                aggregation="mean",
            )

    if domain == "sales" and primary_key_col and currency_cols:
        add_kpi(
            "Number of Orders",
            transaction_count,
            kind="integer",
            formula=f"DISTINCTCOUNT({primary_key_col})",
            icon="ShoppingCart",
            color="blue",
            reason="Selected because this reflects the count of discrete orders or transactions.",
            measure_column=None,
            aggregation="count",
        )

    if primary_measure_col:
        date_col = next((col for col in schema["date_columns"] if col in df.columns), None)
        if date_col:
            working = df[[date_col, primary_measure_col]].copy()
            working[date_col] = pd.to_datetime(working[date_col], errors="coerce")
            working = working.dropna(subset=[date_col, primary_measure_col])
            if not working.empty:
                monthly = working.set_index(date_col).resample("ME")[primary_measure_col].sum().dropna()
                if len(monthly) >= 2:
                    best_idx = monthly.idxmax()
                    worst_idx = monthly.idxmin()
                    measure_kind = "currency" if classify_measure_column(primary_measure_col, df[primary_measure_col].dropna().head(100)) == "currency" else "number"
                    add_kpi(
                        "Best / Worst Performing Period",
                        f"Best: {best_idx.strftime('%b %Y')} ({_format_metric_value(monthly.loc[best_idx], measure_kind)}) | Worst: {worst_idx.strftime('%b %Y')} ({_format_metric_value(monthly.loc[worst_idx], measure_kind)})",
                        kind="text",
                        formula=f"SUM({primary_measure_col}) by month",
                        icon="Calendar",
                        color="blue",
                        measure_column=primary_measure_col,
                        aggregation="sum",
                    )

    if primary_measure_col:
        dimension_candidates = [
            col for col in schema["categorical_columns"]
            if col != primary_measure_col and col != primary_key_col and col not in schema["date_columns"] and df[col].nunique(dropna=True) >= 5
        ]
        if dimension_candidates:
            concentration_dim = max(dimension_candidates, key=lambda col: df[col].nunique(dropna=True))
            grouped = df.dropna(subset=[concentration_dim, primary_measure_col]).groupby(concentration_dim)[primary_measure_col].sum().sort_values(ascending=False)
            if not grouped.empty and grouped.sum() > 0:
                top_n = max(1, math.ceil(len(grouped) * 0.2))
                concentration_ratio = (grouped.head(top_n).sum() / grouped.sum() * 100) if grouped.sum() else 0.0
                add_kpi(
                    "Concentration Ratio",
                    concentration_ratio,
                    kind="percentage",
                    formula=f"SUM(top 20% {concentration_dim}) / SUM({primary_measure_col}) * 100",
                    icon="Target",
                    color="purple",
                    measure_column=primary_measure_col,
                    aggregation="sum",
                )

    entity_col = next((col for col in [customer_col, product_col, region_col, category_col] if col and col != primary_measure_col and df[col].nunique(dropna=True) >= 3), None)
    if entity_col and primary_measure_col:
        entity_counts = df[entity_col].dropna().value_counts()
        if len(entity_counts) >= 2:
            new_entities = entity_counts[entity_counts == 1]
            returning_entities = entity_counts[entity_counts > 1]
            if not new_entities.empty or not returning_entities.empty:
                new_measure = float(df.loc[df[entity_col].isin(new_entities.index), primary_measure_col].sum()) if not new_entities.empty else 0.0
                returning_measure = float(df.loc[df[entity_col].isin(returning_entities.index), primary_measure_col].sum()) if not returning_entities.empty else 0.0
                total_measure = float(pd.to_numeric(df[primary_measure_col], errors="coerce").sum())
                new_share = (new_measure / total_measure * 100) if total_measure else 0.0
                returning_share = (returning_measure / total_measure * 100) if total_measure else 0.0
                add_kpi(
                    "New vs Returning Entity Split",
                    f"New {new_share:.1f}% / Returning {returning_share:.1f}%",
                    kind="text",
                    formula=f"Measure share by {entity_col} frequency",
                    icon="Activity",
                    color="blue",
                    measure_column=primary_measure_col,
                    aggregation="sum",
                )

    total_cells = len(df) * len(df.columns)
    non_null_cells = int(df.notna().sum().sum())
    completeness = (non_null_cells / total_cells * 100) if total_cells else 100.0
    add_kpi(
        "Data Completeness Score",
        completeness,
        kind="percentage",
        formula="Non-null cells / Total cells * 100",
        icon="Database",
        color="emerald",
        measure_column=None,
        aggregation=None,
    )

    for kpi in kpis:
        if kpi.get("kind") == "percentage" and kpi.get("confidence") == "low":
            kpi["warning"] = "Low confidence: this percentage KPI is outside typical bounds and may indicate a misclassified column."

    return kpis[:15]


def build_suggested_charts(
    df: pd.DataFrame,
    schema: Dict[str, Any],
    domain: str,
) -> List[Dict[str, Any]]:
    if df.empty:
        return []

    value_col = _find_best_column(df, REVENUE_PATTERNS, prefer_numeric=True) or _find_best_column(df, COST_PATTERNS, prefer_numeric=True) or (schema["numeric_columns"][0] if schema["numeric_columns"] else None)
    date_col = schema["date_columns"][0] if schema["date_columns"] else None
    categorical_columns = [
        col for col in schema["categorical_columns"]
        if col != value_col and col != date_col and col not in schema["id_columns"]
    ]
    comparison_col = _find_best_column(df, PRODUCT_PATTERNS + CATEGORY_PATTERNS + REGION_PATTERNS + CUSTOMER_PATTERNS) or (categorical_columns[0] if categorical_columns else None)
    category_col = _find_best_column(df, CATEGORY_PATTERNS) or comparison_col
    quantity_col = _find_best_column(df, QUANTITY_PATTERNS, prefer_numeric=True) or next((col for col in schema["numeric_columns"] if classify_measure_column(col, df[col].dropna().head(100)) == "count"), None)
    cost_col = _find_best_column(df, COST_PATTERNS, prefer_numeric=True) or next((col for col in schema["numeric_columns"] if any(token in col.lower() for token in COST_PATTERNS) and pd.api.types.is_numeric_dtype(df[col])), None)
    donut_col = next((col for col in categorical_columns if 3 <= df[col].nunique(dropna=True) <= 8), None) or comparison_col
    top_item_col = next((col for col in categorical_columns if df[col].nunique(dropna=True) >= 5), None) or comparison_col
    discount_col = next((col for col in schema["numeric_columns"] if any(token in col.lower() for token in DISCOUNT_PATTERNS) and pd.api.types.is_numeric_dtype(df[col])), None)
    rate_cols = [col for col in schema["numeric_columns"] if classify_measure_column(col, df[col].dropna().head(100)) == "rate"]

    charts: List[Dict[str, Any]] = []
    agg_mode = _resolve_measure_aggregation(value_col, df)

    if date_col:
        charts.append(
            {
                "id": "trend_over_time",
                "type": "line",
                "title": f"{domain.title()} Trend Over Time",
                "x_axis": date_col,
                "y_axis": value_col or "record_count",
                "aggregation": "sum" if value_col else "count",
                "formula": f"SUM({value_col}) by {date_col}" if value_col else f"COUNTROWS() by {date_col}",
                "data": _build_time_series(df, date_col, value_col),
            }
        )

    if comparison_col:
        charts.append(
            {
                "id": "comparison_chart",
                "type": "bar",
                "title": f"{comparison_col.replace('_', ' ').title()} Comparison",
                "x_axis": comparison_col,
                "y_axis": value_col or "record_count",
                "aggregation": "sum" if value_col else "count",
                "formula": f"SUM({value_col}) by {comparison_col}" if value_col else f"COUNTROWS() by {comparison_col}",
                "data": _aggregate_dimension(df, comparison_col, value_col),
            }
        )

    if value_col and category_col and category_col != value_col:
        category_revenue = _aggregate_dimension(df, category_col, value_col, limit=10)
        if category_revenue:
            charts.append(
                {
                    "id": "revenue_by_category",
                    "type": "horizontal-bar",
                    "title": f"Revenue by {category_col.replace('_', ' ').title()}",
                    "x_axis": category_col,
                    "y_axis": value_col,
                    "aggregation": "sum",
                    "formula": f"SUM({value_col}) by {category_col}",
                    "data": category_revenue,
                }
            )

    if quantity_col and category_col and category_col != quantity_col:
        category_units = _aggregate_dimension(df, category_col, quantity_col, limit=10)
        if category_units:
            charts.append(
                {
                    "id": "units_by_category",
                    "type": "horizontal-bar",
                    "title": f"Units by {category_col.replace('_', ' ').title()}",
                    "x_axis": category_col,
                    "y_axis": quantity_col,
                    "aggregation": "sum",
                    "formula": f"SUM({quantity_col}) by {category_col}",
                    "data": category_units,
                }
            )

    if value_col and category_col and cost_col and cost_col != value_col and cost_col != category_col:
        profit_by_category = []
        category_data = df[[category_col, value_col, cost_col]].copy()
        category_data = category_data.dropna(subset=[category_col])
        if not category_data.empty:
            category_data["profit"] = pd.to_numeric(category_data[value_col], errors="coerce") - pd.to_numeric(category_data[cost_col], errors="coerce")
            grouped = category_data.groupby(category_col)["profit"].sum().sort_values(ascending=False).head(10)
            profit_by_category = [{"name": str(name), "value": float(val)} for name, val in grouped.items()]
        if profit_by_category:
            charts.append(
                {
                    "id": "profit_by_category",
                    "type": "horizontal-bar",
                    "title": f"Profit by {category_col.replace('_', ' ').title()}",
                    "x_axis": category_col,
                    "y_axis": "profit",
                    "aggregation": "sum",
                    "formula": f"SUM({value_col} - {cost_col}) by {category_col}",
                    "data": profit_by_category,
                }
            )

    payment_method_col = next((col for col in ["payment_method", "payment", "paymenttype", "method", "payment_mode"] if col in df.columns), None)
    if payment_method_col:
        payment_data = _aggregate_dimension(df, payment_method_col, value_col if value_col and payment_method_col != value_col else None, limit=10)
        if payment_data:
            charts.append(
                {
                    "id": "payment_method_distribution",
                    "type": "donut",
                    "title": f"{payment_method_col.replace('_', ' ').title()} Distribution",
                    "x_axis": payment_method_col,
                    "y_axis": value_col or "record_count",
                    "aggregation": agg_mode if value_col and payment_method_col != value_col else "count",
                    "formula": f"{agg_mode.upper()}({value_col}) by {payment_method_col}" if value_col else f"COUNTROWS() by {payment_method_col}",
                    "data": payment_data,
                }
            )

    if donut_col:
        charts.append(
            {
                "id": "distribution_chart",
                "type": "donut",
                "title": f"{donut_col.replace('_', ' ').title()} Distribution",
                "x_axis": donut_col,
                "y_axis": value_col or "record_count",
                "aggregation": agg_mode if value_col and donut_col != value_col else "count",
                "formula": f"{agg_mode.upper()}({value_col}) by {donut_col}" if value_col else f"COUNTROWS() by {donut_col}",
                "data": _aggregate_dimension(df, donut_col, value_col if value_col and donut_col != value_col else None),
            }
        )

    if top_item_col:
        charts.append(
            {
                "id": "top_items_chart",
                "type": "horizontal-bar",
                "title": f"Top 10 {top_item_col.replace('_', ' ').title()}",
                "x_axis": top_item_col,
                "y_axis": value_col or "record_count",
                "aggregation": "sum" if value_col else "count",
                "formula": f"SUM({value_col}) by {top_item_col}" if value_col else f"COUNTROWS() by {top_item_col}",
                "data": _aggregate_dimension(df, top_item_col, value_col, limit=10),
            }
        )

    if discount_col and value_col:
        primary_total = float(pd.to_numeric(df[value_col], errors="coerce").sum())
        discount_total = float(pd.to_numeric(df[discount_col], errors="coerce").sum())
        retained_total = max(primary_total - discount_total, 0.0)
        charts.append(
            {
                "id": "discount_breakdown",
                "type": "pie",
                "title": "Revenue Retained vs Discount Given",
                "x_axis": "bucket",
                "y_axis": "share",
                "aggregation": "sum",
                "formula": f"SUM({value_col}) - SUM({discount_col}) vs SUM({discount_col})",
                "data": [
                    {"name": "Revenue Retained", "value": retained_total},
                    {"name": "Discount Given", "value": discount_total},
                ],
            }
        )

    if len(categorical_columns) >= 2 and value_col:
        first_dim = categorical_columns[0]
        second_dim = categorical_columns[1]
        if df[first_dim].nunique(dropna=True) >= 2 and df[second_dim].nunique(dropna=True) >= 2:
            top_first = df.dropna(subset=[first_dim]).groupby(first_dim)[value_col].sum().sort_values(ascending=False).head(8).index.tolist()
            second_levels = [val for val in df.dropna(subset=[second_dim])[second_dim].astype(str).unique()[:6]]
            if top_first and second_levels:
                stacked_data = []
                for label in top_first:
                    row = {"name": str(label)}
                    for second_value in second_levels:
                        subset = df[(df[first_dim].astype(str) == str(label)) & (df[second_dim].astype(str) == second_value)]
                        row[second_value] = float(pd.to_numeric(subset[value_col], errors="coerce").sum()) if not subset.empty else 0.0
                    stacked_data.append(row)
                if stacked_data:
                    charts.append(
                        {
                            "id": "stacked_measure_breakdown",
                            "type": "stacked-bar",
                            "title": f"{first_dim.replace('_', ' ').title()} by {second_dim.replace('_', ' ').title()}",
                            "x_axis": first_dim,
                            "y_axis": value_col,
                            "aggregation": "sum",
                            "formula": f"SUM({value_col}) by {first_dim} and {second_dim}",
                            "series": second_levels,
                            "data": stacked_data,
                        }
                    )

    if value_col and len(schema["numeric_columns"]) >= 2:
        secondary_measure = next((col for col in schema["numeric_columns"] if col != value_col and pd.api.types.is_numeric_dtype(df[col]) and classify_measure_column(col, df[col].dropna().head(100)) in {"currency", "count"}), None)
        if secondary_measure:
            group_dim = comparison_col or top_item_col or categorical_columns[0] if categorical_columns else None
            if group_dim:
                grouped = df.dropna(subset=[group_dim]).groupby(group_dim).agg({value_col: "sum", secondary_measure: "sum"}).sort_values(value_col, ascending=False).head(8)
                if not grouped.empty:
                    grouped_data = []
                    for label, row in grouped.iterrows():
                        grouped_data.append({"name": str(label), "primary_measure": float(row[value_col]), "secondary_measure": float(row[secondary_measure])})
                    charts.append(
                        {
                            "id": "dual_measure_comparison",
                            "type": "grouped-bar",
                            "title": f"{value_col.replace('_', ' ').title()} vs {secondary_measure.replace('_', ' ').title()}",
                            "x_axis": group_dim,
                            "y_axis": "value",
                            "aggregation": "sum",
                            "formula": f"SUM({value_col}) vs SUM({secondary_measure}) by {group_dim}",
                            "series": ["primary_measure", "secondary_measure"],
                            "data": grouped_data,
                        }
                    )

    if rate_cols and value_col:
        rate_col = rate_cols[0]
        buckets = [(0, 5), (5, 10), (10, 15), (15, 100)]
        bucket_data = []
        for lower, upper in buckets:
            mask = pd.to_numeric(df[rate_col], errors="coerce")
            if lower == 15:
                bucket_mask = mask >= 15
            else:
                bucket_mask = mask.between(lower, upper, inclusive="left")
            bucket_values = df.loc[bucket_mask, value_col]
            bucket_data.append({"name": f"{lower}-{upper}%" if upper < 100 else f"{lower}%+", "value": float(pd.to_numeric(bucket_values, errors="coerce").mean()) if not bucket_values.empty else 0.0})
        charts.append(
            {
                "id": "rate_impact_chart",
                "type": "correlation-bar",
                "title": f"{rate_col.replace('_', ' ').title()} Impact on {value_col.replace('_', ' ').title()}",
                "x_axis": rate_col,
                "y_axis": value_col,
                "aggregation": "avg",
                "formula": f"AVG({value_col}) by {rate_col} buckets",
                "data": [item for item in bucket_data if item["value"] is not None],
            }
        )

    if date_col and comparison_col:
        heatmap_source = df[[date_col, comparison_col] + ([value_col] if value_col else [])].copy()
        heatmap_source[date_col] = pd.to_datetime(heatmap_source[date_col], errors="coerce")
        heatmap_source = heatmap_source.dropna(subset=[date_col, comparison_col])
        if not heatmap_source.empty:
            heatmap_source["month_bucket"] = heatmap_source[date_col].dt.strftime("%Y-%m")
            if value_col and value_col in heatmap_source.columns:
                pivot = heatmap_source.pivot_table(index=comparison_col, columns="month_bucket", values=value_col, aggfunc="sum", fill_value=0)
            else:
                pivot = heatmap_source.assign(record_count=1).pivot_table(index=comparison_col, columns="month_bucket", values="record_count", aggfunc="sum", fill_value=0)
            charts.append(
                {
                    "id": "heatmap_chart",
                    "type": "heatmap",
                    "title": f"{comparison_col.replace('_', ' ').title()} Heatmap",
                    "x_axis": "month_bucket",
                    "y_axis": comparison_col,
                    "aggregation": "sum" if value_col else "count",
                    "formula": f"SUM({value_col}) by {comparison_col} and month" if value_col else f"COUNTROWS() by {comparison_col} and month",
                    "data": pivot.reset_index().to_dict(orient="records"),
                }
            )

    return [chart for chart in charts if chart.get("data")]


def build_dashboard_payload(df: pd.DataFrame) -> Dict[str, Any]:
    row_count_before = len(df)
    logger.info("[dashboard] stage=dashboard rows_before=%s columns=%s", row_count_before, len(df.columns))
    schema = detect_schema(df)
    date_validation = validate_and_prepare_dates(df, schema["date_columns"])
    if date_validation["warnings"]:
        logger.warning("Date validation warnings: %s", date_validation["warnings"])
    logger.info("[validate] stage=validate rows=%s columns=%s", len(df), len(df.columns))
    domain = infer_dataset_domain(df, schema)
    data_model = build_data_model(df, schema, domain)
    dataset_summary = build_dataset_summary(df, schema, domain)
    kpis = generate_kpis(df, schema, domain)

    value_col = _find_best_column(df, REVENUE_PATTERNS, prefer_numeric=True) or _find_best_column(df, COST_PATTERNS, prefer_numeric=True) or (schema["numeric_columns"][0] if schema["numeric_columns"] else None)
    date_col = schema["date_columns"][0] if schema["date_columns"] else None
    time_intelligence = compute_time_intelligence(df, date_col, value_col, kind="currency" if value_col else "integer")
    charts = build_suggested_charts(df, schema, domain)

    leaderboard_col = _find_best_column(df, ["salesperson", "rep", "seller", "agent", "employee", "owner"])
    leaderboard = []
    if leaderboard_col and pd.api.types.is_numeric_dtype(df[value_col]) if value_col else False:
        pass

    if leaderboard_col and value_col and pd.api.types.is_numeric_dtype(df[value_col]):
        grouped = df.dropna(subset=[leaderboard_col, value_col]).groupby(leaderboard_col)[value_col].sum().sort_values(ascending=False).head(10)
        leaderboard = [{"name": str(name), "value": float(val)} for name, val in grouped.items()]

    preferred_filters: List[Dict[str, Any]] = []
    if date_col:
        preferred_filters.append({"field": date_col, "type": "date_range", "label": date_col.replace("_", " ").title(), "drilldown": ["Year", "Quarter", "Month", "Day"]})
    for col in [
        _find_best_column(df, CATEGORY_PATTERNS),
        _find_best_column(df, REGION_PATTERNS),
        _find_best_column(df, STATUS_PATTERNS),
    ]:
        if col and all(existing["field"] != col for existing in preferred_filters):
            preferred_filters.append({"field": col, "type": "category", "label": col.replace("_", " ").title()})

    preview_cols = list(df.columns[: min(8, len(df.columns))])
    preview_df = df[preview_cols].copy().head(10)
    for col in preview_df.columns:
        if pd.api.types.is_datetime64_any_dtype(preview_df[col]):
            preview_df[col] = preview_df[col].dt.strftime("%Y-%m-%d")
    preview_df = preview_df.replace({np.nan: None})

    totals = {"Rows": int(len(df)), "Columns": int(len(df.columns))}
    if value_col:
        totals["Total Amount"] = float(df[value_col].sum())

    insights = generate_insights(df, schema, domain, kpis, charts)
    computed_insights = []
    if kpis:
        top_kpi = max(kpis, key=lambda item: float(item.get("raw", 0)) if isinstance(item.get("raw"), (int, float)) else 0)
        computed_insights.append({
            "title": "Primary KPI focus",
            "summary": f"{top_kpi['label']} is the strongest headline metric at {top_kpi['value']}.",
        })
    if charts:
        chart_summary = next((chart for chart in charts if chart.get("title") and "Category" in chart.get("title", "")), None)
        if chart_summary:
            computed_insights.append({
                "title": "Category momentum",
                "summary": f"The {chart_summary['title']} view highlights the most influential categories in the current slice.",
            })
    if not computed_insights:
        computed_insights = [{"title": "Dashboard summary", "summary": "The current view is ready for deeper analysis."}]
    top_level_charts = [
        {
            "type": chart["type"],
            "title": chart["title"],
            "x_axis": chart["x_axis"],
            "y_axis": chart["y_axis"],
            "aggregation": chart["aggregation"],
        }
        for chart in charts
    ]

    row_count_after = len(df)
    logger.info("[dashboard] stage=dashboard rows_after=%s", row_count_after)
    audit_row_count_changes("dashboard_payload_generation", row_count_before, row_count_after, reason="Final dataframe validated before KPI/chart generation")

    dashboard_config = {
        "title": f"{domain.title()} Intelligence Dashboard",
        "subtitle": f"Auto-generated from the latest uploaded dataset ({len(df):,} rows, {len(df.columns)} columns)",
        "filters": preferred_filters,
        "charts": charts,
        "table": {
            "title": "Detailed Breakdown",
            "columns": preview_cols,
            "data": preview_df.to_dict(orient="records"),
            "totals": totals,
        },
        "layout": {
            "kpi_cards": "top",
            "visuals": [chart["type"] for chart in charts],
            "interactive": True,
            "drilldown": bool(preferred_filters),
            "drilldown_levels": ["Year", "Quarter", "Month", "Day"] if date_col else [],
            "dark_theme_ready": True,
        },
    }

    return {
        "dataset_domain": domain,
        "dataset_summary": dataset_summary,
        "cleaned_columns": list(df.columns),
        "kpis": kpis,
        "charts": top_level_charts,
        "filters": preferred_filters,
        "leaderboard": leaderboard,
        "insights": insights,
        "ai_insights": computed_insights,
        "schema": schema,
        "data_model": data_model,
        "time_intelligence": time_intelligence,
        "kpi_formulas": [{"label": item["label"], "formula": item.get("formula", ""), "value": item["value"]} for item in kpis],
        "suggested_charts": [
            {
                "title": chart["title"],
                "type": chart["type"],
                "mapping": {
                    "x_axis": chart["x_axis"],
                    "y_axis": chart["y_axis"],
                    "aggregation": chart["aggregation"],
                },
            }
            for chart in charts
        ],
        "dashboard_config": dashboard_config,
    }
