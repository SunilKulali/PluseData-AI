-- ============================================================
-- DataIntel AI Platform — MySQL 8.0+ Schema
-- ============================================================
-- Differences from PostgreSQL version:
--   • UUID → CHAR(36) with uuid() default via triggers
--   • TIMESTAMPTZ → DATETIME(6) (MySQL has no timezone-aware type)
--   • JSONB → JSON
--   • NUMERIC(20,4) → DECIMAL(20,4)
--   • BIGINT stays BIGINT
--   • pg_trgm extension → MySQL FULLTEXT index
--   • uuid-ossp → application-layer UUID or UUID() function
--   • LANGUAGE plpgsql triggers → MySQL DELIMITER syntax
--   • ON DELETE SET NULL / CASCADE → supported in MySQL InnoDB
-- ============================================================

-- Use your database first:
-- CREATE DATABASE dataintel CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
-- USE dataintel;

SET FOREIGN_KEY_CHECKS = 0;
SET sql_mode = 'STRICT_TRANS_TABLES,NO_ZERO_DATE,NO_ZERO_IN_DATE,ERROR_FOR_DIVISION_BY_ZERO';


-- ──────────────────────────────────────────────────────────────
-- HELPER: uuid_generate_v4() equivalent
-- MySQL 8.0+ has UUID() but it returns v1.
-- We use UUID() for simplicity; swap to a UDF for true v4.
-- ──────────────────────────────────────────────────────────────
Create database Ai;
use Ai;

-- ──────────────────────────────────────────────────────────────
-- 1. FILE UPLOADS
-- ──────────────────────────────────────────────────────────────
CREATE TABLE file_uploads (
    id              CHAR(36)        NOT NULL DEFAULT (UUID()),
    filename        VARCHAR(500)    NOT NULL,
    original_name   VARCHAR(500)    NOT NULL,
    file_type       VARCHAR(20)     NOT NULL
                        COMMENT 'csv | xlsx | json | pdf | docx | txt',
    file_size_bytes BIGINT          NULL,
    storage_path    TEXT            NULL,
    upload_status   VARCHAR(20)     NOT NULL DEFAULT 'uploaded'
                        COMMENT 'uploaded | indexed | failed',
    indexed_chunks  INT             NOT NULL DEFAULT 0,
    uploaded_at     DATETIME(6)     NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at      DATETIME(6)     NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
                                             ON UPDATE CURRENT_TIMESTAMP(6),

    PRIMARY KEY (id),
    INDEX idx_file_uploads_type   (file_type),
    INDEX idx_file_uploads_status (upload_status),
    FULLTEXT INDEX ft_file_uploads_name (filename, original_name)
                        -- replaces pg_trgm for fuzzy/keyword search
) ENGINE=InnoDB
  DEFAULT CHARSET=utf8mb4
  COLLATE=utf8mb4_unicode_ci
  COMMENT='Tracks all uploaded files and their indexing state';


-- ──────────────────────────────────────────────────────────────
-- 2. CLEANING JOBS
-- ──────────────────────────────────────────────────────────────
CREATE TABLE cleaning_jobs (
    id                  CHAR(36)        NOT NULL DEFAULT (UUID()),
    upload_id           CHAR(36)        NULL,
    status              VARCHAR(20)     NOT NULL DEFAULT 'pending'
                            COMMENT 'pending | running | success | failed',
    rows_before         INT             NULL,
    rows_after          INT             NULL,
    cols_count          INT             NULL,
    duplicates_removed  INT             NOT NULL DEFAULT 0,
    nulls_filled        INT             NOT NULL DEFAULT 0,
    outliers_removed    INT             NOT NULL DEFAULT 0,
    types_fixed         INT             NOT NULL DEFAULT 0,
    text_normalized     INT             NOT NULL DEFAULT 0,
    cleaning_summary    TEXT            NULL,
    ai_suggestions      TEXT            NULL,
    cleaned_file_path   TEXT            NULL,
    error_message       TEXT            NULL,
    started_at          DATETIME(6)     NULL,
    completed_at        DATETIME(6)     NULL,
    created_at          DATETIME(6)     NOT NULL DEFAULT CURRENT_TIMESTAMP(6),

    PRIMARY KEY (id),
    INDEX idx_cleaning_jobs_upload  (upload_id),
    INDEX idx_cleaning_jobs_status  (status),
    INDEX idx_cleaning_jobs_created (created_at),

    CONSTRAINT fk_cleaning_upload
        FOREIGN KEY (upload_id)
        REFERENCES file_uploads(id)
        ON DELETE SET NULL
        ON UPDATE CASCADE
) ENGINE=InnoDB
  DEFAULT CHARSET=utf8mb4
  COLLATE=utf8mb4_unicode_ci
  COMMENT='Data cleaning pipeline runs and their results';


-- ──────────────────────────────────────────────────────────────
-- 3. KPI RESULTS
-- ──────────────────────────────────────────────────────────────
CREATE TABLE kpi_results (
    id              CHAR(36)        NOT NULL DEFAULT (UUID()),
    cleaning_job_id CHAR(36)        NULL,
    kpi_name        VARCHAR(200)    NOT NULL,
    kpi_value       DECIMAL(20, 4)  NULL,       -- NUMERIC → DECIMAL in MySQL
    kpi_value_fmt   VARCHAR(100)    NULL
                        COMMENT 'Human-readable, e.g. "$2.84M"',
    kpi_change      VARCHAR(50)     NULL
                        COMMENT 'Period delta, e.g. "+14.2%"',
    kpi_icon        VARCHAR(100)    NULL,
    color_class     VARCHAR(50)     NULL,
    computed_at     DATETIME(6)     NOT NULL DEFAULT CURRENT_TIMESTAMP(6),

    PRIMARY KEY (id),
    INDEX idx_kpi_results_job (cleaning_job_id),

    CONSTRAINT fk_kpi_cleaning_job
        FOREIGN KEY (cleaning_job_id)
        REFERENCES cleaning_jobs(id)
        ON DELETE CASCADE
        ON UPDATE CASCADE
) ENGINE=InnoDB
  DEFAULT CHARSET=utf8mb4
  COLLATE=utf8mb4_unicode_ci
  COMMENT='Business KPIs extracted per cleaning job';


-- ──────────────────────────────────────────────────────────────
-- 4. DASHBOARD JOBS
-- ──────────────────────────────────────────────────────────────
CREATE TABLE dashboard_jobs (
    id              CHAR(36)        NOT NULL DEFAULT (UUID()),
    cleaning_job_id CHAR(36)        NULL,
    status          VARCHAR(20)     NOT NULL DEFAULT 'pending'
                        COMMENT 'pending | running | success | failed',
    pbix_file_path  TEXT            NULL,
    pbi_dataset_id  VARCHAR(200)    NULL
                        COMMENT 'Power BI REST API dataset ID',
    pbi_report_id   VARCHAR(200)    NULL
                        COMMENT 'Power BI REST API report ID',
    embed_url       TEXT            NULL
                        COMMENT 'Power BI Embedded iframe URL',
    error_message   TEXT            NULL,
    created_at      DATETIME(6)     NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    completed_at    DATETIME(6)     NULL,

    PRIMARY KEY (id),
    INDEX idx_dashboard_jobs_cleaning (cleaning_job_id),
    INDEX idx_dashboard_jobs_status   (status),

    CONSTRAINT fk_dashboard_cleaning_job
        FOREIGN KEY (cleaning_job_id)
        REFERENCES cleaning_jobs(id)
        ON DELETE SET NULL
        ON UPDATE CASCADE
) ENGINE=InnoDB
  DEFAULT CHARSET=utf8mb4
  COLLATE=utf8mb4_unicode_ci
  COMMENT='Power BI dashboard generation jobs';


-- ──────────────────────────────────────────────────────────────
-- 5a. CHAT SESSIONS
-- ──────────────────────────────────────────────────────────────
CREATE TABLE chat_sessions (
    id          CHAR(36)        NOT NULL DEFAULT (UUID()),
    title       VARCHAR(500)    NULL,
    upload_id   CHAR(36)        NULL,
    created_at  DATETIME(6)     NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    updated_at  DATETIME(6)     NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
                                         ON UPDATE CURRENT_TIMESTAMP(6),

    PRIMARY KEY (id),
    INDEX idx_chat_sessions_upload  (upload_id),
    INDEX idx_chat_sessions_created (created_at),

    CONSTRAINT fk_chat_session_upload
        FOREIGN KEY (upload_id)
        REFERENCES file_uploads(id)
        ON DELETE SET NULL
        ON UPDATE CASCADE
) ENGINE=InnoDB
  DEFAULT CHARSET=utf8mb4
  COLLATE=utf8mb4_unicode_ci
  COMMENT='RAG chatbot conversation sessions';


-- ──────────────────────────────────────────────────────────────
-- 5b. CHAT MESSAGES
-- ──────────────────────────────────────────────────────────────
CREATE TABLE chat_messages (
    id          CHAR(36)        NOT NULL DEFAULT (UUID()),
    session_id  CHAR(36)        NOT NULL,
    role        VARCHAR(20)     NOT NULL
                    COMMENT 'user | assistant',
    content     TEXT            NOT NULL,
    sources     JSON            NULL,   -- JSONB → JSON (MySQL 8.0+)
    tokens_used INT             NULL,
    latency_ms  INT             NULL,
    created_at  DATETIME(6)     NOT NULL DEFAULT CURRENT_TIMESTAMP(6),

    PRIMARY KEY (id),
    INDEX idx_chat_messages_session (session_id),
    INDEX idx_chat_messages_created (created_at DESC),
    FULLTEXT INDEX ft_chat_messages_content (content),

    CONSTRAINT fk_chat_message_session
        FOREIGN KEY (session_id)
        REFERENCES chat_sessions(id)
        ON DELETE CASCADE
        ON UPDATE CASCADE
) ENGINE=InnoDB
  DEFAULT CHARSET=utf8mb4
  COLLATE=utf8mb4_unicode_ci
  COMMENT='Individual messages within a chat session';


-- ──────────────────────────────────────────────────────────────
-- 6. VALIDATION JOBS
-- ──────────────────────────────────────────────────────────────
CREATE TABLE validation_jobs (
    id              CHAR(36)        NOT NULL DEFAULT (UUID()),
    upload_id       CHAR(36)        NULL,
    status          VARCHAR(20)     NOT NULL DEFAULT 'pending'
                        COMMENT 'pending | running | success | failed',
    total_cells     INT             NULL,
    valid_cells     INT             NULL,
    error_count     INT             NOT NULL DEFAULT 0,
    warning_count   INT             NOT NULL DEFAULT 0,
    issues          JSON            NULL,   -- JSONB → JSON
    ai_suggestions  TEXT            NULL,
    created_at      DATETIME(6)     NOT NULL DEFAULT CURRENT_TIMESTAMP(6),

    PRIMARY KEY (id),
    INDEX idx_validation_upload (upload_id),
    INDEX idx_validation_status (status),

    CONSTRAINT fk_validation_upload
        FOREIGN KEY (upload_id)
        REFERENCES file_uploads(id)
        ON DELETE SET NULL
        ON UPDATE CASCADE
) ENGINE=InnoDB
  DEFAULT CHARSET=utf8mb4
  COLLATE=utf8mb4_unicode_ci
  COMMENT='S2T validator run results per uploaded file';


-- ──────────────────────────────────────────────────────────────
-- 7. ER EXTRACTIONS
-- ──────────────────────────────────────────────────────────────
CREATE TABLE er_extractions (
    id              CHAR(36)        NOT NULL DEFAULT (UUID()),
    upload_id       CHAR(36)        NULL,
    entities        JSON            NULL,
    attributes      JSON            NULL,
    relationships   JSON            NULL,
    mermaid_diagram TEXT            NULL,
    created_at      DATETIME(6)     NOT NULL DEFAULT CURRENT_TIMESTAMP(6),

    PRIMARY KEY (id),
    INDEX idx_er_extractions_upload (upload_id),

    CONSTRAINT fk_er_upload
        FOREIGN KEY (upload_id)
        REFERENCES file_uploads(id)
        ON DELETE SET NULL
        ON UPDATE CASCADE
) ENGINE=InnoDB
  DEFAULT CHARSET=utf8mb4
  COLLATE=utf8mb4_unicode_ci
  COMMENT='Entity-relationship extraction results per file';


-- ──────────────────────────────────────────────────────────────
-- TRIGGERS — updated_at automation
-- MySQL does not support triggers with RETURNS TRIGGER like PL/pgSQL.
-- updated_at is handled via ON UPDATE CURRENT_TIMESTAMP(6) on the
-- column definition above (for file_uploads, chat_sessions).
-- For tables that do NOT have ON UPDATE on the column we add explicit
-- BEFORE UPDATE triggers below.
-- ──────────────────────────────────────────────────────────────

DELIMITER $$

-- cleaning_jobs has no updated_at column (matches original schema)
-- dashboard_jobs has no updated_at column (matches original schema)
-- All tables that need auto-update already use ON UPDATE CURRENT_TIMESTAMP(6)

-- Optional: audit trigger example — log status changes on cleaning_jobs
CREATE TABLE IF NOT EXISTS cleaning_jobs_audit (
    audit_id        BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    cleaning_job_id CHAR(36)        NOT NULL,
    old_status      VARCHAR(20),
    new_status      VARCHAR(20),
    changed_at      DATETIME(6)     NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    PRIMARY KEY (audit_id),
    INDEX idx_audit_job (cleaning_job_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
  COMMENT='Audit log for cleaning job status transitions';

CREATE TRIGGER trg_cleaning_jobs_status_audit
AFTER UPDATE ON cleaning_jobs
FOR EACH ROW
BEGIN
    IF OLD.status <> NEW.status THEN
        INSERT INTO cleaning_jobs_audit (cleaning_job_id, old_status, new_status)
        VALUES (NEW.id, OLD.status, NEW.status);
    END IF;
END$$

DELIMITER ;

SET FOREIGN_KEY_CHECKS = 1;


-- ──────────────────────────────────────────────────────────────
-- USEFUL VIEWS
-- ──────────────────────────────────────────────────────────────

-- Summary: files with their latest cleaning job status
CREATE OR REPLACE VIEW v_file_cleaning_summary AS
SELECT
    fu.id                               AS file_id,
    fu.original_name,
    fu.file_type,
    fu.file_size_bytes,
    fu.upload_status,
    fu.uploaded_at,
    cj.id                               AS latest_job_id,
    cj.status                           AS cleaning_status,
    cj.rows_before,
    cj.rows_after,
    cj.duplicates_removed,
    cj.nulls_filled,
    cj.completed_at                     AS cleaned_at
FROM file_uploads fu
LEFT JOIN cleaning_jobs cj
    ON cj.upload_id = fu.id
    AND cj.created_at = (
        SELECT MAX(c2.created_at)
        FROM cleaning_jobs c2
        WHERE c2.upload_id = fu.id
    );

-- Summary: KPI dashboard per cleaning job
CREATE OR REPLACE VIEW v_kpi_dashboard AS
SELECT
    cj.id           AS job_id,
    fu.original_name,
    cj.status       AS job_status,
    cj.rows_after   AS clean_rows,
    kr.kpi_name,
    kr.kpi_value,
    kr.kpi_value_fmt,
    kr.kpi_change,
    kr.computed_at
FROM cleaning_jobs cj
JOIN file_uploads   fu ON fu.id = cj.upload_id
JOIN kpi_results    kr ON kr.cleaning_job_id = cj.id
ORDER BY cj.created_at DESC, kr.kpi_name;

-- Summary: chat session message counts
CREATE OR REPLACE VIEW v_chat_session_stats AS
SELECT
    cs.id           AS session_id,
    cs.title,
    fu.original_name AS linked_file,
    COUNT(cm.id)    AS message_count,
    SUM(cm.tokens_used) AS total_tokens,
    MIN(cm.created_at)  AS first_message,
    MAX(cm.created_at)  AS last_message
FROM chat_sessions cs
LEFT JOIN file_uploads  fu ON fu.id = cs.upload_id
LEFT JOIN chat_messages cm ON cm.session_id = cs.id
GROUP BY cs.id, cs.title, fu.original_name;

-- ──────────────────────────────────────────────────────────────
-- SAMPLE INSERTS — smoke test
-- ──────────────────────────────────────────────────────────────

INSERT INTO file_uploads (id, filename, original_name, file_type, file_size_bytes, upload_status)
VALUES
    (UUID(), 'retail_q1_2024_abc123.xlsx', 'retail_q1_2024.xlsx', 'xlsx', 2048000, 'indexed'),
    (UUID(), 'customers_jan_def456.csv',   'customers_jan.csv',   'csv',  512000,  'uploaded');

-- ============================================================
-- END OF SCHEMA
-- ============================================================

SELECT USER();
SHOW VARIABLES LIKE 'port';
SHOW DATABASES;