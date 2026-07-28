"""
Jobs Router — poll job status for async operations
GET  /jobs/{job_id}   → get single job status
GET  /jobs            → list recent jobs
"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional, Any
from datetime import datetime

from workers.job_queue import job_queue, JobStatus

router = APIRouter(prefix="/jobs", tags=["Job Queue"])


class JobResponse(BaseModel):
    id: str
    name: str
    status: JobStatus
    progress: int
    message: str
    result: Optional[Any] = None
    error: Optional[str] = None
    created_at: datetime
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    duration_seconds: Optional[float] = None


def _job_to_response(job) -> JobResponse:
    duration = None
    if job.started_at and job.completed_at:
        duration = (job.completed_at - job.started_at).total_seconds()
    return JobResponse(
        id=job.id,
        name=job.name,
        status=job.status,
        progress=job.progress,
        message=job.message,
        result=job.result if job.status == JobStatus.SUCCESS else None,
        error=job.error,
        created_at=job.created_at,
        started_at=job.started_at,
        completed_at=job.completed_at,
        duration_seconds=duration,
    )


@router.get("/{job_id}", response_model=JobResponse, summary="Poll job status")
async def get_job(job_id: str):
    job = job_queue.get(job_id)
    if not job:
        raise HTTPException(404, f"Job {job_id} not found")
    return _job_to_response(job)


@router.get("", response_model=list[JobResponse], summary="List recent jobs")
async def list_jobs(limit: int = 20):
    jobs = job_queue.get_all(limit=limit)
    return [_job_to_response(j) for j in jobs]
