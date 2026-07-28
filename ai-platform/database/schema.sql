-- ============================================================
-- DataIntel AI Platform — PostgreSQL Schema
-- ============================================================

-- Extensions
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pg_trgm";  -- for fuzzy text search

-- ──────────────────────────────────────────────────────────────
-- 1. FILE UPLOADS — tracks all uploaded files
-- ──────────────────────────────────────────────────────────────
CREATE TABLE file_uploads (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    filename        VARCHAR(500)    NOT NULL,
    original_name   VARCHAR(500)    NOT NULL,
    file_type       VARCHAR(20)     NOT NULL,  -- csv, xlsx, json, pdf, docx, txt
    file_size_bytes BIGINT,
    storage_path    TEXT,
    upload_status   VARCHAR(20)     NOT NULL DEFAULT 'uploaded',  -- uploaded, indexed, failed
    indexed_chunks  INT             DEFAULT 0,
    uploaded_at     TIMESTAMPTZ     NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ     NOT NULL DEFAULT NOW()
);

-- ──────────────────────────────────────────────────────────────
-- 2. CLEANING JOBS — data cleaning pipeline results
-- ──────────────────────────────────────────────────────────────
CREATE TABLE cleaning_jobs (
    id                  UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    upload_id           UUID REFERENCES file_uploads(id) ON DELETE SET NULL,
    status              VARCHAR(20)     NOT NULL DEFAULT 'pending',  -- pending, running, success, failed
    rows_before         INT,
    rows_after          INT,
    cols_count          INT,
    duplicates_removed  INT             DEFAULT 0,
    nulls_filled        INT             DEFAULT 0,
    outliers_removed    INT             DEFAULT 0,
    types_fixed         INT             DEFAULT 0,
    text_normalized     INT             DEFAULT 0,
    cleaning_summary    TEXT,
    ai_suggestions      TEXT,
    cleaned_file_path   TEXT,
    error_message       TEXT,
    started_at          TIMESTAMPTZ,
    completed_at        TIMESTAMPTZ,
    created_at          TIMESTAMPTZ     NOT NULL DEFAULT NOW()
);

-- ──────────────────────────────────────────────────────────────
-- 3. KPI RESULTS — business KPIs extracted per cleaning job
-- ──────────────────────────────────────────────────────────────
CREATE TABLE kpi_results (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    cleaning_job_id UUID REFERENCES cleaning_jobs(id) ON DELETE CASCADE,
    kpi_name        VARCHAR(200)    NOT NULL,
    kpi_value       NUMERIC(20, 4),
    kpi_value_fmt   VARCHAR(100),   -- formatted string, e.g. "$2.84M"
    kpi_change      VARCHAR(50),    -- e.g. "+14.2%"
    kpi_icon        VARCHAR(100),
    color_class     VARCHAR(50),
    computed_at     TIMESTAMPTZ     NOT NULL DEFAULT NOW()
);

-- ──────────────────────────────────────────────────────────────
-- 4. DASHBOARD JOBS — Power BI dashboard generation
-- ──────────────────────────────────────────────────────────────
CREATE TABLE dashboard_jobs (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    cleaning_job_id UUID REFERENCES cleaning_jobs(id) ON DELETE SET NULL,
    status          VARCHAR(20)     NOT NULL DEFAULT 'pending',
    pbix_file_path  TEXT,
    pbi_dataset_id  VARCHAR(200),   -- Power BI REST API dataset ID
    pbi_report_id   VARCHAR(200),   -- Power BI REST API report ID
    embed_url       TEXT,           -- Power BI Embedded URL
    error_message   TEXT,
    created_at      TIMESTAMPTZ     NOT NULL DEFAULT NOW(),
    completed_at    TIMESTAMPTZ
);

-- ──────────────────────────────────────────────────────────────
-- 5. CHAT SESSIONS — RAG chatbot conversation history
-- ──────────────────────────────────────────────────────────────
CREATE TABLE chat_sessions (
    id          UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    title       VARCHAR(500),
    upload_id   UUID REFERENCES file_uploads(id) ON DELETE SET NULL,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE chat_messages (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    session_id      UUID REFERENCES chat_sessions(id) ON DELETE CASCADE,
    role            VARCHAR(20)     NOT NULL,  -- user, assistant
    content         TEXT            NOT NULL,
    sources         JSONB,          -- retrieved document sources
    tokens_used     INT,
    latency_ms      INT,
    created_at      TIMESTAMPTZ     NOT NULL DEFAULT NOW()
);

CREATE TABLE visitor_logs (
    id          UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    email       VARCHAR(320)    NOT NULL UNIQUE,
    username    VARCHAR(120),
    latitude    DOUBLE PRECISION,
    longitude   DOUBLE PRECISION,
    first_seen  TIMESTAMPTZ    NOT NULL DEFAULT NOW(),
    last_seen   TIMESTAMPTZ,
    visit_count INT            NOT NULL DEFAULT 1
);

-- ──────────────────────────────────────────────────────────────
-- 6. VALIDATION RESULTS — S2T validator output
-- ──────────────────────────────────────────────────────────────
CREATE TABLE validation_jobs (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    upload_id       UUID REFERENCES file_uploads(id) ON DELETE SET NULL,
    status          VARCHAR(20)     NOT NULL DEFAULT 'pending',
    total_cells     INT,
    valid_cells     INT,
    error_count     INT             DEFAULT 0,
    warning_count   INT             DEFAULT 0,
    issues          JSONB,          -- full issues array
    ai_suggestions  TEXT,
    created_at      TIMESTAMPTZ     NOT NULL DEFAULT NOW()
);

-- ──────────────────────────────────────────────────────────────
-- 7. ER EXTRACTION RESULTS
-- ──────────────────────────────────────────────────────────────
CREATE TABLE er_extractions (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    upload_id       UUID REFERENCES file_uploads(id) ON DELETE SET NULL,
    entities        JSONB,
    attributes      JSONB,
    relationships   JSONB,
    mermaid_diagram TEXT,
    created_at      TIMESTAMPTZ     NOT NULL DEFAULT NOW()
);

-- ──────────────────────────────────────────────────────────────
-- INDEXES
-- ──────────────────────────────────────────────────────────────
CREATE INDEX idx_cleaning_jobs_upload ON cleaning_jobs(upload_id);
CREATE INDEX idx_cleaning_jobs_status ON cleaning_jobs(status);
CREATE INDEX idx_kpi_results_job ON kpi_results(cleaning_job_id);
CREATE INDEX idx_chat_messages_session ON chat_messages(session_id);
CREATE INDEX idx_chat_messages_created ON chat_messages(created_at DESC);
CREATE INDEX idx_validation_upload ON validation_jobs(upload_id);
CREATE INDEX idx_file_uploads_type ON file_uploads(file_type);
CREATE INDEX idx_file_uploads_status ON file_uploads(upload_status);

-- ──────────────────────────────────────────────────────────────
-- UPDATED_AT TRIGGER
-- ──────────────────────────────────────────────────────────────
CREATE OR REPLACE FUNCTION update_updated_at()
RETURNS TRIGGER AS $$
BEGIN NEW.updated_at = NOW(); RETURN NEW; END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_file_uploads_updated
    BEFORE UPDATE ON file_uploads
    FOR EACH ROW EXECUTE FUNCTION update_updated_at();

CREATE TRIGGER trg_chat_sessions_updated
    BEFORE UPDATE ON chat_sessions
    FOR EACH ROW EXECUTE FUNCTION update_updated_at();
