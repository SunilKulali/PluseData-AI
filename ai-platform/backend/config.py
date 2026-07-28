"""
Application Configuration — Pydantic Settings
Loads from .env file with type validation and defaults.
"""

from pydantic_settings import BaseSettings
from pydantic import field_validator
from typing import List
import os


class Settings(BaseSettings):
    # ── App ──────────────────────────────────────────────────────
    APP_NAME: str = "DataIntel AI Platform"
    APP_VERSION: str = "2.0.0"
    DEBUG: bool = False
    LOG_LEVEL: str = "info"

    # ── Server ───────────────────────────────────────────────────
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    WORKERS: int = 4

    # ── CORS ─────────────────────────────────────────────────────
    CORS_ORIGINS: str = "http://localhost:3000,http://127.0.0.1:3000,http://localhost:3001,http://127.0.0.1:3001,http://localhost:5173,http://127.0.0.1:5173"

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def parse_cors(cls, v: str) -> str:
        return v  # stored as string, parsed on access

    @property
    def cors_origins_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",")]

    # ── OpenAI ───────────────────────────────────────────────────
    OPENAI_API_KEY: str = ""
    OPENAI_MODEL: str = "gpt-4o-mini"
    OPENAI_EMBEDDING_MODEL: str = "text-embedding-3-small"
    OPENAI_MAX_TOKENS: int = 1500
    OPENAI_TEMPERATURE: float = 0.0

    # ── Database ─────────────────────────────────────────────────
    DATABASE_URL: str = "postgresql+asyncpg://postgres:password@localhost:5432/dataintel"
    SYNC_DATABASE_URL: str = "postgresql://postgres:password@localhost:5432/dataintel"
    DB_POOL_SIZE: int = 10
    DB_MAX_OVERFLOW: int = 20

    # ── FAISS ────────────────────────────────────────────────────
    FAISS_INDEX_PATH: str = "./faiss_index"
    FAISS_CHUNK_SIZE: int = 1000
    FAISS_CHUNK_OVERLAP: int = 200
    FAISS_RETRIEVAL_K: int = 6
    FAISS_FETCH_K: int = 20

    # ── File Storage ─────────────────────────────────────────────
    UPLOAD_DIR: str = "./uploads"
    OUTPUT_DIR: str = "./outputs"
    MAX_FILE_SIZE_MB: int = 100

    @property
    def max_file_size_bytes(self) -> int:
        return self.MAX_FILE_SIZE_MB * 1024 * 1024

    # ── Power BI ─────────────────────────────────────────────────
    PBI_TENANT_ID: str = ""
    PBI_CLIENT_ID: str = ""
    PBI_CLIENT_SECRET: str = ""
    PBI_WORKSPACE_ID: str = ""

    @property
    def pbi_configured(self) -> bool:
        return all([
            self.PBI_TENANT_ID,
            self.PBI_CLIENT_ID,
            self.PBI_CLIENT_SECRET,
            self.PBI_WORKSPACE_ID,
        ])

    # ── Security ─────────────────────────────────────────────────
    SECRET_KEY: str = "change-me-in-production"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60

    # ── Email / Notifications ────────────────────────────────────
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_USE_TLS: bool = True
    EMAIL_FROM: str = "noreply@pulsedata.ai"
    NOTIFICATION_EMAIL: str = "sunilkulali638@gmail.com"

    # ── Background Workers ───────────────────────────────────────
    MAX_WORKERS: int = 4
    JOB_HISTORY_SIZE: int = 100

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = True
        extra = "ignore"


# Global singleton
settings = Settings()


def ensure_dirs():
    """Create required directories on startup."""
    for d in [settings.UPLOAD_DIR, settings.OUTPUT_DIR, settings.FAISS_INDEX_PATH]:
        os.makedirs(d, exist_ok=True)
