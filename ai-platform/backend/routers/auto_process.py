"""
Automated Processing Router — One-Click Upload + Clean + Dashboard
POST /auto-process — Upload file and automatically:
  1. Clean the dataset
  2. Validate data quality
  3. Generate KPIs and Power BI dashboard
  Returns: Job ID for tracking, or immediate results if fast
GET /auto-process/{job_id} — Get status and results
"""

from fastapi import APIRouter, UploadFile, File, HTTPException, BackgroundTasks
from fastapi.responses import FileResponse
import os
import tempfile
import logging
import uuid
from datetime import datetime
from typing import Optional, Dict, Any
import pandas as pd
import asyncio

from services.pipeline_service import process_dataset_file

logger = logging.getLogger(__name__)
router = APIRouter()

# Job tracker (in production, use database or Redis)
_jobs: Dict[str, Dict[str, Any]] = {}


@router.post("/auto-process", summary="Upload file and auto-process (clean → validate → dashboard)")
async def auto_process_file(file: UploadFile = File(...), background_tasks: BackgroundTasks = BackgroundTasks()):
    """
    One-click automated pipeline:
    1. Upload CSV/Excel/JSON file
    2. Automatically clean dataset
    3. Validate data quality
    4. Generate KPIs and dashboard
    
    Returns job_id for tracking status.
    """
    allowed = {".csv", ".xlsx", ".json", ".txt"}
    ext = os.path.splitext(file.filename)[1].lower()
    if ext not in allowed:
        raise HTTPException(400, f"Unsupported file type: {ext}. Allowed: {allowed}")

    content = await file.read()
    with tempfile.NamedTemporaryFile(suffix=ext, delete=False) as tmp:
        tmp.write(content)
        tmp_path = tmp.name

    job_id = str(uuid.uuid4())
    _jobs[job_id] = {
        "id": job_id,
        "status": "queued",
        "filename": file.filename,
        "created_at": datetime.now().isoformat(),
        "progress": 0,
        "message": "Processing started...",
        "cleaned_path": None,
        "dashboard_path": None,
        "kpis": None,
        "error": None,
        "stats": {}
    }

    # Run processing in background
    background_tasks.add_task(_process_file_pipeline, job_id, tmp_path, ext, file.filename)

    return {
        "job_id": job_id,
        "status": "queued",
        "message": "Processing started. Check status with GET /auto-process/{job_id}",
        "filename": file.filename
    }


async def _process_file_pipeline(job_id: str, tmp_path: str, ext: str, original_filename: str):
    """Background task: Execute full pipeline"""
    try:
        job = _jobs[job_id]
        
        # ============ STEP 1: CLEAN DATASET ============
        job["status"] = "cleaning"
        job["progress"] = 20
        job["message"] = "🧹 Cleaning dataset..."
        logger.info(f"[{job_id}] Starting data cleaning")

        pipeline_result = await process_dataset_file(tmp_path, ext, original_filename)
        df: pd.DataFrame = pipeline_result["dataframe"]

        cleaned_path = pipeline_result["cleaned_path"]
        job["cleaned_path"] = cleaned_path
        job["progress"] = 40
        job["message"] = "✓ Dataset cleaned"
        logger.info(f"[{job_id}] Cleaning complete. Shape: {df.shape}")

        job["status"] = "validating"
        job["progress"] = 60
        job["message"] = "🔍 Validating data quality..."
        logger.info(f"[{job_id}] Starting validation")

        validation_stats = pipeline_result["validation_stats"]
        job["stats"]["validation"] = validation_stats
        job["progress"] = 70
        job["message"] = "✓ Data validated"
        logger.info(f"[{job_id}] Validation complete. Quality score: {validation_stats.get('quality_score', 'N/A')}")

        job["status"] = "generating"
        job["progress"] = 80
        job["message"] = "📊 Generating dashboard..."
        logger.info(f"[{job_id}] Starting dashboard generation")

        dashboard_payload = pipeline_result["dashboard_payload"]
        dashboard_path = pipeline_result["dashboard_path"]
        job["dashboard_path"] = dashboard_path
        job["kpis"] = dashboard_payload
        job["stats"]["kpis_count"] = len(dashboard_payload.get("kpis", []))
        job["progress"] = 95
        job["message"] = "✓ Dashboard generated"
        logger.info(f"[{job_id}] Dashboard generation complete")

        # ============ COMPLETE ============
        job["status"] = "completed"
        job["progress"] = 100
        job["message"] = "✅ All processing complete!"
        job["completed_at"] = datetime.now().isoformat()
        logger.info(f"[{job_id}] Pipeline complete")

    except Exception as e:
        logger.error(f"[{job_id}] Pipeline failed: {str(e)}", exc_info=True)
        job["status"] = "failed"
        job["error"] = str(e)
        job["message"] = f"❌ Error: {str(e)}"
    finally:
        # Cleanup temp file
        if os.path.exists(tmp_path):
            os.unlink(tmp_path)


@router.get("/auto-process/{job_id}", summary="Check processing status")
async def get_job_status(job_id: str):
    """Get current status of a processing job"""
    job = _jobs.get(job_id)
    if not job:
        raise HTTPException(404, f"Job {job_id} not found")
    return job


@router.get("/auto-process/{job_id}/download/cleaned", summary="Download cleaned dataset")
async def download_cleaned(job_id: str):
    """Download the cleaned Excel file"""
    job = _jobs.get(job_id)
    if not job:
        raise HTTPException(404, f"Job {job_id} not found")
    
    path = job.get("cleaned_path")
    if not path or not os.path.exists(path):
        raise HTTPException(404, "Cleaned dataset not found")
    
    return FileResponse(
        path,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        filename="cleaned_dataset.xlsx",
    )


@router.get("/auto-process/{job_id}/download/dashboard", summary="Download generated dashboard")
async def download_dashboard(job_id: str):
    """Download the generated Power BI dashboard"""
    job = _jobs.get(job_id)
    if not job:
        raise HTTPException(404, f"Job {job_id} not found")
    
    path = job.get("dashboard_path")
    if not path or not os.path.exists(path):
        raise HTTPException(404, "Dashboard not found")
    
    return FileResponse(
        path,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        filename="dataintel_dashboard.xlsx",
    )


@router.get("/auto-process/jobs/list", summary="List recent processing jobs")
async def list_jobs(limit: int = 10):
    """Get list of recent jobs"""
    sorted_jobs = sorted(
        _jobs.values(),
        key=lambda x: x.get("created_at", ""),
        reverse=True
    )
    return sorted_jobs[:limit]


def _validate_data_quality(df: pd.DataFrame) -> Dict[str, Any]:
    """
    Calculate data quality metrics:
    - Missing values %
    - Duplicate rows %
    - Numeric column ranges
    - Categorical cardinality
    - Overall quality score
    """
    total_cells = df.size
    missing_cells = df.isna().sum().sum()
    duplicate_rows = df.duplicated().sum()
    
    missing_pct = (missing_cells / total_cells * 100) if total_cells > 0 else 0
    duplicate_pct = (duplicate_rows / len(df) * 100) if len(df) > 0 else 0
    
    # Quality score: 100% - (missing% + duplicate%) weighted
    quality_score = max(0, 100 - (missing_pct * 0.6 + duplicate_pct * 0.4))
    
    quality_level = (
        "Excellent" if quality_score >= 95 else
        "Good" if quality_score >= 85 else
        "Fair" if quality_score >= 70 else
        "Poor"
    )
    
    return {
        "total_rows": len(df),
        "total_columns": len(df.columns),
        "missing_values_pct": round(missing_pct, 2),
        "duplicate_rows_pct": round(duplicate_pct, 2),
        "quality_score": round(quality_score, 2),
        "quality_level": quality_level,
        "column_info": {
            col: {
                "type": str(df[col].dtype),
                "missing_pct": round(df[col].isna().sum() / len(df) * 100, 2),
                "unique_values": df[col].nunique()
            }
            for col in df.columns[:10]  # First 10 columns
        }
    }
