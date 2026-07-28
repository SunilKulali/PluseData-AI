"""Initial schema — all tables

Revision ID: 001_initial
Revises:
Create Date: 2025-01-01 00:00:00.000000
"""

from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "001_initial"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # ── file_uploads ──────────────────────────────────────────
    op.create_table(
        "file_uploads",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("filename", sa.String(500), nullable=False),
        sa.Column("original_name", sa.String(500), nullable=False),
        sa.Column("file_type", sa.String(20), nullable=False),
        sa.Column("file_size_bytes", sa.BigInteger(), nullable=True),
        sa.Column("storage_path", sa.Text(), nullable=True),
        sa.Column("upload_status", sa.String(20), nullable=False, server_default="uploaded"),
        sa.Column("indexed_chunks", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("uploaded_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("idx_file_uploads_type", "file_uploads", ["file_type"])
    op.create_index("idx_file_uploads_status", "file_uploads", ["upload_status"])

    # ── cleaning_jobs ─────────────────────────────────────────
    op.create_table(
        "cleaning_jobs",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("upload_id", sa.String(36), sa.ForeignKey("file_uploads.id", ondelete="SET NULL"), nullable=True),
        sa.Column("status", sa.String(20), nullable=False, server_default="pending"),
        sa.Column("rows_before", sa.Integer(), nullable=True),
        sa.Column("rows_after", sa.Integer(), nullable=True),
        sa.Column("cols_count", sa.Integer(), nullable=True),
        sa.Column("duplicates_removed", sa.Integer(), server_default="0"),
        sa.Column("nulls_filled", sa.Integer(), server_default="0"),
        sa.Column("outliers_removed", sa.Integer(), server_default="0"),
        sa.Column("types_fixed", sa.Integer(), server_default="0"),
        sa.Column("text_normalized", sa.Integer(), server_default="0"),
        sa.Column("cleaning_summary", sa.Text(), nullable=True),
        sa.Column("ai_suggestions", sa.Text(), nullable=True),
        sa.Column("cleaned_file_path", sa.Text(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("started_at", sa.DateTime(), nullable=True),
        sa.Column("completed_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("idx_cleaning_jobs_upload", "cleaning_jobs", ["upload_id"])
    op.create_index("idx_cleaning_jobs_status", "cleaning_jobs", ["status"])

    # ── kpi_results ───────────────────────────────────────────
    op.create_table(
        "kpi_results",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("cleaning_job_id", sa.String(36), sa.ForeignKey("cleaning_jobs.id", ondelete="CASCADE"), nullable=True),
        sa.Column("kpi_name", sa.String(200), nullable=False),
        sa.Column("kpi_value", sa.Numeric(20, 4), nullable=True),
        sa.Column("kpi_value_fmt", sa.String(100), nullable=True),
        sa.Column("kpi_change", sa.String(50), nullable=True),
        sa.Column("kpi_icon", sa.String(100), nullable=True),
        sa.Column("color_class", sa.String(50), nullable=True),
        sa.Column("computed_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("idx_kpi_results_job", "kpi_results", ["cleaning_job_id"])

    # ── dashboard_jobs ────────────────────────────────────────
    op.create_table(
        "dashboard_jobs",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("cleaning_job_id", sa.String(36), sa.ForeignKey("cleaning_jobs.id", ondelete="SET NULL"), nullable=True),
        sa.Column("status", sa.String(20), nullable=False, server_default="pending"),
        sa.Column("pbix_file_path", sa.Text(), nullable=True),
        sa.Column("pbi_dataset_id", sa.String(200), nullable=True),
        sa.Column("pbi_report_id", sa.String(200), nullable=True),
        sa.Column("embed_url", sa.Text(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("completed_at", sa.DateTime(), nullable=True),
    )

    # ── chat_sessions ─────────────────────────────────────────
    op.create_table(
        "chat_sessions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("title", sa.String(500), nullable=True),
        sa.Column("upload_id", sa.String(36), sa.ForeignKey("file_uploads.id", ondelete="SET NULL"), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )

    # ── chat_messages ─────────────────────────────────────────
    op.create_table(
        "chat_messages",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("session_id", sa.String(36), sa.ForeignKey("chat_sessions.id", ondelete="CASCADE"), nullable=True),
        sa.Column("role", sa.String(20), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("sources", postgresql.JSONB(), nullable=True),
        sa.Column("tokens_used", sa.Integer(), nullable=True),
        sa.Column("latency_ms", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("idx_chat_messages_session", "chat_messages", ["session_id"])
    op.create_index("idx_chat_messages_created", "chat_messages", ["created_at"])

    op.create_table(
        "visitor_logs",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("email", sa.String(320), nullable=False, unique=True),
        sa.Column("username", sa.String(120), nullable=True),
        sa.Column("latitude", sa.Float(), nullable=True),
        sa.Column("longitude", sa.Float(), nullable=True),
        sa.Column("first_seen", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("last_seen", sa.DateTime(), nullable=True),
        sa.Column("visit_count", sa.Integer(), nullable=False, server_default="1"),
    )

    # ── validation_jobs ───────────────────────────────────────
    op.create_table(
        "validation_jobs",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("upload_id", sa.String(36), sa.ForeignKey("file_uploads.id", ondelete="SET NULL"), nullable=True),
        sa.Column("status", sa.String(20), nullable=False, server_default="pending"),
        sa.Column("total_cells", sa.Integer(), nullable=True),
        sa.Column("valid_cells", sa.Integer(), nullable=True),
        sa.Column("error_count", sa.Integer(), server_default="0"),
        sa.Column("warning_count", sa.Integer(), server_default="0"),
        sa.Column("issues", postgresql.JSONB(), nullable=True),
        sa.Column("ai_suggestions", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("idx_validation_upload", "validation_jobs", ["upload_id"])

    # ── er_extractions ────────────────────────────────────────
    op.create_table(
        "er_extractions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("upload_id", sa.String(36), sa.ForeignKey("file_uploads.id", ondelete="SET NULL"), nullable=True),
        sa.Column("entities", postgresql.JSONB(), nullable=True),
        sa.Column("attributes", postgresql.JSONB(), nullable=True),
        sa.Column("relationships", postgresql.JSONB(), nullable=True),
        sa.Column("mermaid_diagram", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )


def downgrade() -> None:
    op.drop_table("er_extractions")
    op.drop_table("validation_jobs")
    op.drop_table("visitor_logs")
    op.drop_table("chat_messages")
    op.drop_table("chat_sessions")
    op.drop_table("dashboard_jobs")
    op.drop_table("kpi_results")
    op.drop_table("cleaning_jobs")
    op.drop_table("file_uploads")
