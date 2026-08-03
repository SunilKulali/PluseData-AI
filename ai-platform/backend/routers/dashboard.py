"""
BI Dashboard Router
POST /generate-dashboard  → KPI generation + Power BI .pbix creation
GET /download-dashboard   → Download .pbix file
"""

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
import os, json, logging
from typing import Dict, Any

from services.kpi_service import build_dashboard_payload
from services.powerbi_service import generate_pbix

logger = logging.getLogger(__name__)
router = APIRouter()

_session: dict = {}


@router.post("/generate-dashboard", summary="Generate KPIs and Power BI dashboard")
async def generate_dashboard():
    """
    Uses the last cleaned dataset from /clean-data session to:
    1. Compute business KPIs
    2. Generate a Power BI .pbix file
    """
    # Import session from data_cleaner router
    from routers.data_cleaner import _session as clean_session
    df = clean_session.get("cleaned_df")

    if df is None:
        raise HTTPException(400, "No cleaned dataset found. Run /clean-data first.")

    try:
        dashboard_payload = build_dashboard_payload(df)
        pbix_path = generate_pbix(df, dashboard_payload)
        _session["pbix_path"] = pbix_path
        _session["dashboard_payload"] = dashboard_payload
        _session["df"] = df
        return {"status": "success", **dashboard_payload, "dashboard_ready": True}
    except Exception as e:
        logger.error(f"Dashboard generation failed: {e}")
        raise HTTPException(500, str(e))


@router.get("/download-dashboard", summary="Download the generated Power BI-ready Excel file")
async def download_dashboard():
    path = _session.get("pbix_path")
    if not path or not os.path.exists(path):
        raise HTTPException(404, "No dashboard found. Run /generate-dashboard first.")
    return FileResponse(
        path,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        filename="dataintel_dashboard.xlsx",
    )
