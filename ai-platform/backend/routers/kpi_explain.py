import logging
from typing import Any, Dict, List, Optional

import pandas as pd
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from services.rag_service import RAGService

logger = logging.getLogger(__name__)
router = APIRouter()

rag_service = RAGService()


class KPIExplainRequest(BaseModel):
    kpi_name: str
    measure_column: Optional[str] = None
    aggregation: str = "sum"
    top_n: int = 5


class KPIExplainResponse(BaseModel):
    explanation: str
    breakdown: List[Dict[str, Any]]
    used_dimensions: List[str]


def _coerce_numeric(series: pd.Series) -> pd.Series:
    try:
        return pd.to_numeric(series, errors="coerce")
    except Exception:
        return pd.Series([pd.NA] * len(series), index=series.index)


def _build_breakdown(df: pd.DataFrame, measure_column: Optional[str], aggregation: str, top_n: int) -> Dict[str, Any]:
    if df.empty:
        return {"explanation": "Not enough data to explain this metric.", "breakdown": [], "used_dimensions": []}

    categorical_cols = [
        col for col in df.columns
        if col != measure_column and df[col].nunique(dropna=True) <= min(20, max(2, len(df) // 3)) and df[col].dtype != "float64"
    ]

    if not categorical_cols:
        return {"explanation": "Not enough categorical data to explain this metric.", "breakdown": [], "used_dimensions": []}

    numeric_col = measure_column or next((col for col in df.columns if pd.api.types.is_numeric_dtype(df[col])), None)
    if not numeric_col:
        return {"explanation": "Not enough numeric data to explain this metric.", "breakdown": [], "used_dimensions": []}

    values = _coerce_numeric(df[numeric_col])
    if values.dropna().empty:
        return {"explanation": "Not enough numeric data to explain this metric.", "breakdown": [], "used_dimensions": []}

    agg_map = {
        "sum": lambda s: s.sum(),
        "mean": lambda s: s.mean(),
        "count": lambda s: s.count(),
        "max": lambda s: s.max(),
        "min": lambda s: s.min(),
    }
    agg_fn = agg_map.get((aggregation or "sum").lower(), agg_map["sum"])

    breakdown_rows: List[Dict[str, Any]] = []
    for dimension in categorical_cols[:3]:
        grouped = df.groupby(dimension, dropna=False)[numeric_col].agg(agg_fn)
        grouped = grouped.dropna()
        if grouped.empty:
            continue
        ranked = grouped.sort_values(ascending=False).head(top_n)
        for label, value in ranked.items():
            breakdown_rows.append({
                "dimension": dimension,
                "value": str(label),
                "metric": float(value),
            })

    if not breakdown_rows:
        return {"explanation": "Not enough categorical data to explain this metric.", "breakdown": [], "used_dimensions": []}

    breakdown_rows.sort(key=lambda row: row["metric"], reverse=True)
    summary = breakdown_rows[:top_n]
    return {
        "explanation": None,
        "breakdown": summary,
        "used_dimensions": list(dict.fromkeys(item["dimension"] for item in summary)),
    }


@router.post("/kpi/explain", summary="Explain a KPI by breaking it down across dimensions")
async def explain_kpi(request: KPIExplainRequest) -> KPIExplainResponse:
    from routers.dashboard import _session as dashboard_session

    df = dashboard_session.get("df")
    if df is None:
        payload = dashboard_session.get("dashboard_payload") or {}
        df = payload.get("dataframe") if isinstance(payload, dict) else None

    if df is None:
        raise HTTPException(400, "No dataset found. Run the dashboard flow first.")

    if not isinstance(df, pd.DataFrame):
        raise HTTPException(400, "The current dataset is not available in the expected format.")

    result = _build_breakdown(df, request.measure_column, request.aggregation, request.top_n)
    breakdown = result["breakdown"]
    used_dimensions = result["used_dimensions"]

    if not breakdown:
        return KPIExplainResponse(
            explanation="Not enough categorical data to explain this metric.",
            breakdown=[],
            used_dimensions=[],
        )

    prompt = (
        f"Explain in 2-3 sentences why the KPI '{request.kpi_name}' is at its current level. "
        f"Use the following real dimension breakdowns as evidence, and reference the most important values with concrete numbers. "
        f"Be concise, business-focused, and avoid generic phrasing.\n\n"
        f"Breakdowns:\n"
        + "\n".join(
            f"- {row['dimension']} = {row['value']}: {row['metric']:.2f}"
            for row in breakdown[:8]
        )
    )

    if not rag_service.chain and rag_service.fallback_dataframe is not None:
        top_items = breakdown[:3]
        parts = []
        for row in top_items:
            metric = row.get("metric")
            # Format metric: integer if whole, else two decimals
            if isinstance(metric, (int,)) or (isinstance(metric, float) and float(metric).is_integer()):
                metric_text = f"{int(metric)}"
            else:
                metric_text = f"{metric:.2f}"
            parts.append(f"{row['dimension']} {row['value']} ({metric_text})")
        explanation = f"Based on the uploaded dataset, the top contributors to {request.kpi_name} are: " + ", ".join(parts) + "."
    else:
        try:
            llm_response = await rag_service.llm_query(prompt)
            explanation = llm_response.get("response") or "I couldn’t generate an explanation for this metric right now."
        except Exception as exc:
            logger.warning("KPI explanation generation failed: %s", exc)
            explanation = "I couldn’t generate an explanation for this metric right now."

    return KPIExplainResponse(explanation=explanation, breakdown=breakdown, used_dimensions=used_dimensions)
