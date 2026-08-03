"""
DataIntel AI Platform — FastAPI Application
Production-ready with lifespan events, config, structured logging, and all routers.
"""

import logging
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from config import settings, ensure_dirs
from database.db import ensure_visitor_schema
from routers import chat, data_cleaner, er_extractor, s2t_validator, dashboard, jobs, auto_process, visitor, kpi_explain

logging.basicConfig(
    level=getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO),
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    ensure_dirs()
    try:
        await ensure_visitor_schema()
    except Exception as exc:
        logger.warning("Visitor schema migration skipped: %s", exc)
    logger.info(f"🚀 {settings.APP_NAME} v{settings.APP_VERSION} starting up")
    logger.info(f"   OpenAI:   {'✓ configured' if settings.OPENAI_API_KEY else '✗ not set (demo mode)'}")
    logger.info(f"   Power BI: {'✓ configured' if settings.pbi_configured else '✗ not set (local .pbix only)'}")
    yield
    logger.info("Shutting down DataIntel platform")


app = FastAPI(
    title=settings.APP_NAME,
    description="AI-Powered Data Intelligence, Cleaning & BI Automation Platform",
    version=settings.APP_VERSION,
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_origin_regex=r"https?://(localhost|127\.0\.0\.1)(:\d+)?",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def request_timing_middleware(request: Request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    elapsed = (time.perf_counter() - start) * 1000
    response.headers["X-Process-Time-Ms"] = f"{elapsed:.1f}"
    return response


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error(f"Unhandled exception on {request.url.path}: {exc}", exc_info=True)
    return JSONResponse(status_code=500, content={"detail": "An internal server error occurred."})


app.include_router(chat.router, tags=["RAG Chatbot"])
app.include_router(data_cleaner.router, tags=["Data Cleaning"])
app.include_router(er_extractor.router, tags=["ER Extractor"])
app.include_router(s2t_validator.router, tags=["S2T Validator"])
app.include_router(dashboard.router, tags=["BI Dashboard"])
app.include_router(auto_process.router, tags=["Auto Processing Pipeline"])
app.include_router(visitor.router, tags=["Visitor Gate"])
app.include_router(jobs.router)
app.include_router(kpi_explain.router, tags=["KPI Explanation"])


@app.get("/", tags=["System"])
async def root():
    return {
        "name": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "status": "running",
        "modules": ["RAG Chatbot", "ER Extractor", "S2T Validator", "Data Cleaner", "BI Dashboard Generator"],
        "openai_configured": bool(settings.OPENAI_API_KEY),
        "powerbi_configured": settings.pbi_configured,
        "docs": "/docs",
    }


@app.get("/health", tags=["System"])
async def health():
    return {"status": "healthy", "version": settings.APP_VERSION}
