"""
Background Task Worker
Handles long-running jobs asynchronously:
- Data cleaning
- Dashboard generation
- FAISS indexing

Uses FastAPI's BackgroundTasks for simple cases.
In production, replace with Celery + Redis for distributed processing.
"""

import asyncio
import logging
import os
from datetime import datetime
from typing import Optional, Callable, Any
from dataclasses import dataclass, field
from enum import Enum
from collections import deque
import uuid

logger = logging.getLogger(__name__)


class JobStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    SUCCESS = "success"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass
class Job:
    id: str
    name: str
    status: JobStatus = JobStatus.PENDING
    progress: int = 0          # 0-100
    message: str = ""
    result: Any = None
    error: Optional[str] = None
    created_at: datetime = field(default_factory=datetime.utcnow)
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None


class JobQueue:
    """
    In-memory job queue with status tracking.
    Replace with Redis-backed Celery in production.
    """

    def __init__(self, max_history: int = 100):
        self._jobs: dict[str, Job] = {}
        self._queue: deque[str] = deque()
        self._max_history = max_history
        self._workers = 0
        self._max_workers = int(os.getenv("MAX_WORKERS", "4"))

    def submit(self, name: str, fn: Callable, *args, **kwargs) -> str:
        """Submit a job and return its ID."""
        job_id = str(uuid.uuid4())
        job = Job(id=job_id, name=name)
        self._jobs[job_id] = job
        self._queue.append(job_id)
        asyncio.create_task(self._run_job(job_id, fn, *args, **kwargs))
        logger.info(f"Submitted job {job_id}: {name}")
        return job_id

    async def _run_job(self, job_id: str, fn: Callable, *args, **kwargs):
        job = self._jobs.get(job_id)
        if not job:
            return

        # Wait if at worker limit
        while self._workers >= self._max_workers:
            await asyncio.sleep(0.5)

        self._workers += 1
        job.status = JobStatus.RUNNING
        job.started_at = datetime.utcnow()

        try:
            if asyncio.iscoroutinefunction(fn):
                result = await fn(*args, **kwargs)
            else:
                loop = asyncio.get_event_loop()
                result = await loop.run_in_executor(None, lambda: fn(*args, **kwargs))

            job.result = result
            job.status = JobStatus.SUCCESS
            job.progress = 100
            job.message = "Completed successfully"
            logger.info(f"Job {job_id} completed")
        except Exception as e:
            job.status = JobStatus.FAILED
            job.error = str(e)
            job.message = f"Failed: {e}"
            logger.error(f"Job {job_id} failed: {e}")
        finally:
            job.completed_at = datetime.utcnow()
            self._workers -= 1
            if job_id in self._queue:
                try:
                    self._queue.remove(job_id)
                except ValueError:
                    pass

        # Prune old jobs
        if len(self._jobs) > self._max_history:
            oldest = sorted(
                self._jobs.values(),
                key=lambda j: j.created_at
            )
            for old_job in oldest[: len(self._jobs) - self._max_history]:
                del self._jobs[old_job.id]

    def get(self, job_id: str) -> Optional[Job]:
        return self._jobs.get(job_id)

    def get_all(self, limit: int = 20) -> list[Job]:
        jobs = sorted(self._jobs.values(), key=lambda j: j.created_at, reverse=True)
        return jobs[:limit]

    def update_progress(self, job_id: str, progress: int, message: str = ""):
        job = self._jobs.get(job_id)
        if job:
            job.progress = min(100, max(0, progress))
            if message:
                job.message = message


# Global singleton
job_queue = JobQueue()


# ─────────────────────────────────────────────────────────────────
# Convenience wrappers for each module
# ─────────────────────────────────────────────────────────────────

async def submit_cleaning_job(file_path: str, ext: str, upload_id: str) -> str:
    """Submit a data cleaning job and return job_id."""
    from services.cleaning_service import clean_dataset

    async def _clean_with_progress():
        job_queue.update_progress(_job_id, 10, "Loading dataset...")
        result = await clean_dataset(file_path, ext)
        job_queue.update_progress(_job_id, 90, "Finalizing...")
        return result

    _job_id = job_queue.submit(f"clean:{upload_id}", _clean_with_progress)
    return _job_id


async def submit_dashboard_job(cleaning_job_id: str) -> str:
    """Submit a dashboard generation job."""
    from services.kpi_service import generate_kpis
    from services.powerbi_service import generate_pbix
    from routers.data_cleaner import _session as clean_session

    async def _generate():
        df = clean_session.get("cleaned_df")
        if df is None:
            raise ValueError("No cleaned dataframe in session")
        job_queue.update_progress(_job_id, 20, "Computing KPIs...")
        kpis = generate_kpis(df)
        job_queue.update_progress(_job_id, 60, "Generating .pbix file...")
        pbix_path = generate_pbix(df, kpis)
        job_queue.update_progress(_job_id, 95, "Packaging dashboard...")
        return {"kpis": kpis, "pbix_path": pbix_path}

    _job_id = job_queue.submit(f"dashboard:{cleaning_job_id}", _generate)
    return _job_id
