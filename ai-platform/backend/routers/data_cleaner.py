"""
Data Cleaner Router
POST /upload-dataset
POST /clean-data
GET /download-clean-data
"""

from fastapi import APIRouter, UploadFile, File, HTTPException
from fastapi.responses import FileResponse
import os, tempfile, logging
import pandas as pd

from services.cleaning_service import clean_dataset

logger = logging.getLogger(__name__)
router = APIRouter()

# In-memory session store (use Redis in production)
_session: dict = {}


@router.post("/clean-data", summary="Auto-clean an uploaded dataset")
async def clean_data(file: UploadFile = File(...)):
    allowed = {".csv", ".xlsx", ".json", ".txt"}
    ext = os.path.splitext(file.filename)[1].lower()
    if ext not in allowed:
        raise HTTPException(400, f"Unsupported file: {ext}")

    content = await file.read()
    with tempfile.NamedTemporaryFile(suffix=ext, delete=False) as tmp:
        tmp.write(content)
        tmp_path = tmp.name

    try:
        logger.info("[upload] stage=upload filename=%s ext=%s", file.filename, ext)
        result = await clean_dataset(tmp_path, ext)
        df: pd.DataFrame = result.pop("dataframe")

        # Reset downstream session state so analysis is always dataset-specific
        from routers.dashboard import _session as dashboard_session
        dashboard_session.clear()
        _session.clear()

        # Save cleaned file to temp location
        out_path = tmp_path.replace(ext, "_cleaned.xlsx")
        df.to_excel(out_path, index=False, engine="openpyxl")
        _session["cleaned_path"] = out_path
        _session["cleaned_df"] = df
        _session["source_filename"] = file.filename
        logger.info("[clean] stage=clean rows_after=%s columns=%s", len(df), len(df.columns))

        os.unlink(tmp_path)
        return result
    except Exception as e:
        logger.error(f"Cleaning failed: {e}")
        if os.path.exists(tmp_path):
            os.unlink(tmp_path)
        raise HTTPException(500, str(e))


@router.get("/download-clean-data", summary="Download the cleaned dataset as Excel")
async def download_clean_data():
    path = _session.get("cleaned_path")
    if not path or not os.path.exists(path):
        raise HTTPException(404, "No cleaned data found. Run /clean-data first.")
    return FileResponse(
        path,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        filename="cleaned_dataset.xlsx",
    )
