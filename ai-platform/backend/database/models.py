"""
SQLAlchemy ORM Models — mirrors schema.sql
"""

import uuid
from datetime import datetime
from typing import Optional
from sqlalchemy import (
    String, Integer, BigInteger, Text, Numeric, Float,
    DateTime, ForeignKey, JSON
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import UUID, JSONB
from database.db import Base


def new_uuid():
    return str(uuid.uuid4())


class FileUpload(Base):
    __tablename__ = "file_uploads"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    filename: Mapped[str] = mapped_column(String(500), nullable=False)
    original_name: Mapped[str] = mapped_column(String(500), nullable=False)
    file_type: Mapped[str] = mapped_column(String(20), nullable=False)
    file_size_bytes: Mapped[Optional[int]] = mapped_column(BigInteger)
    storage_path: Mapped[Optional[str]] = mapped_column(Text)
    upload_status: Mapped[str] = mapped_column(String(20), default="uploaded")
    indexed_chunks: Mapped[int] = mapped_column(Integer, default=0)
    uploaded_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    cleaning_jobs: Mapped[list["CleaningJob"]] = relationship(back_populates="upload")
    chat_sessions: Mapped[list["ChatSession"]] = relationship(back_populates="upload")


class CleaningJob(Base):
    __tablename__ = "cleaning_jobs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    upload_id: Mapped[Optional[str]] = mapped_column(ForeignKey("file_uploads.id", ondelete="SET NULL"))
    status: Mapped[str] = mapped_column(String(20), default="pending")
    rows_before: Mapped[Optional[int]] = mapped_column(Integer)
    rows_after: Mapped[Optional[int]] = mapped_column(Integer)
    cols_count: Mapped[Optional[int]] = mapped_column(Integer)
    duplicates_removed: Mapped[int] = mapped_column(Integer, default=0)
    nulls_filled: Mapped[int] = mapped_column(Integer, default=0)
    outliers_removed: Mapped[int] = mapped_column(Integer, default=0)
    types_fixed: Mapped[int] = mapped_column(Integer, default=0)
    text_normalized: Mapped[int] = mapped_column(Integer, default=0)
    cleaning_summary: Mapped[Optional[str]] = mapped_column(Text)
    ai_suggestions: Mapped[Optional[str]] = mapped_column(Text)
    cleaned_file_path: Mapped[Optional[str]] = mapped_column(Text)
    error_message: Mapped[Optional[str]] = mapped_column(Text)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    upload: Mapped[Optional[FileUpload]] = relationship(back_populates="cleaning_jobs")
    kpis: Mapped[list["KPIResult"]] = relationship(back_populates="cleaning_job", cascade="all, delete-orphan")
    dashboard: Mapped[Optional["DashboardJob"]] = relationship(back_populates="cleaning_job")


class KPIResult(Base):
    __tablename__ = "kpi_results"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    cleaning_job_id: Mapped[Optional[str]] = mapped_column(ForeignKey("cleaning_jobs.id", ondelete="CASCADE"))
    kpi_name: Mapped[str] = mapped_column(String(200), nullable=False)
    kpi_value: Mapped[Optional[float]] = mapped_column(Numeric(20, 4))
    kpi_value_fmt: Mapped[Optional[str]] = mapped_column(String(100))
    kpi_change: Mapped[Optional[str]] = mapped_column(String(50))
    kpi_icon: Mapped[Optional[str]] = mapped_column(String(100))
    color_class: Mapped[Optional[str]] = mapped_column(String(50))
    computed_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    cleaning_job: Mapped[Optional[CleaningJob]] = relationship(back_populates="kpis")


class DashboardJob(Base):
    __tablename__ = "dashboard_jobs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    cleaning_job_id: Mapped[Optional[str]] = mapped_column(ForeignKey("cleaning_jobs.id", ondelete="SET NULL"))
    status: Mapped[str] = mapped_column(String(20), default="pending")
    pbix_file_path: Mapped[Optional[str]] = mapped_column(Text)
    pbi_dataset_id: Mapped[Optional[str]] = mapped_column(String(200))
    pbi_report_id: Mapped[Optional[str]] = mapped_column(String(200))
    embed_url: Mapped[Optional[str]] = mapped_column(Text)
    error_message: Mapped[Optional[str]] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime)

    cleaning_job: Mapped[Optional[CleaningJob]] = relationship(back_populates="dashboard")


class ChatSession(Base):
    __tablename__ = "chat_sessions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    title: Mapped[Optional[str]] = mapped_column(String(500))
    upload_id: Mapped[Optional[str]] = mapped_column(ForeignKey("file_uploads.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    upload: Mapped[Optional[FileUpload]] = relationship(back_populates="chat_sessions")
    messages: Mapped[list["ChatMessage"]] = relationship(back_populates="session", cascade="all, delete-orphan")


class ChatMessage(Base):
    __tablename__ = "chat_messages"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    session_id: Mapped[Optional[str]] = mapped_column(ForeignKey("chat_sessions.id", ondelete="CASCADE"))
    role: Mapped[str] = mapped_column(String(20), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    sources: Mapped[Optional[dict]] = mapped_column(JSONB)
    tokens_used: Mapped[Optional[int]] = mapped_column(Integer)
    latency_ms: Mapped[Optional[int]] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    session: Mapped[Optional[ChatSession]] = relationship(back_populates="messages")


class VisitorLog(Base):
    __tablename__ = "visitor_logs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    email: Mapped[str] = mapped_column(String(320), nullable=False, unique=True)
    username: Mapped[Optional[str]] = mapped_column(String(120))
    latitude: Mapped[Optional[float]] = mapped_column(Float)
    longitude: Mapped[Optional[float]] = mapped_column(Float)
    first_seen: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    last_seen: Mapped[Optional[datetime]] = mapped_column(DateTime)
    visit_count: Mapped[int] = mapped_column(Integer, default=1)


class ValidationJob(Base):
    __tablename__ = "validation_jobs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    upload_id: Mapped[Optional[str]] = mapped_column(ForeignKey("file_uploads.id", ondelete="SET NULL"))
    status: Mapped[str] = mapped_column(String(20), default="pending")
    total_cells: Mapped[Optional[int]] = mapped_column(Integer)
    valid_cells: Mapped[Optional[int]] = mapped_column(Integer)
    error_count: Mapped[int] = mapped_column(Integer, default=0)
    warning_count: Mapped[int] = mapped_column(Integer, default=0)
    issues: Mapped[Optional[dict]] = mapped_column(JSONB)
    ai_suggestions: Mapped[Optional[str]] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class ERExtraction(Base):
    __tablename__ = "er_extractions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    upload_id: Mapped[Optional[str]] = mapped_column(ForeignKey("file_uploads.id", ondelete="SET NULL"))
    entities: Mapped[Optional[list]] = mapped_column(JSONB)
    attributes: Mapped[Optional[dict]] = mapped_column(JSONB)
    relationships: Mapped[Optional[list]] = mapped_column(JSONB)
    mermaid_diagram: Mapped[Optional[str]] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
