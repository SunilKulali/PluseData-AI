"""
Database — SQLAlchemy async engine + session factory
"""

import os
import logging
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy import text

# Try to read DATABASE_URL from the environment or .env file directly to
# avoid import-order issues during app startup. If the app's pydantic
# settings are available they will be used; otherwise fall back to .env.
logger = logging.getLogger(__name__)

DATABASE_URL = None
try:
    # Prefer pydantic settings if already initialized
    from config import settings
    DATABASE_URL = getattr(settings, "DATABASE_URL", None) or os.getenv("DATABASE_URL")
    DB_POOL_SIZE = getattr(settings, "DB_POOL_SIZE", 10)
    DB_MAX_OVERFLOW = getattr(settings, "DB_MAX_OVERFLOW", 20)
except Exception:
    DATABASE_URL = os.getenv("DATABASE_URL")
    DB_POOL_SIZE = int(os.getenv("DB_POOL_SIZE", "10"))
    DB_MAX_OVERFLOW = int(os.getenv("DB_MAX_OVERFLOW", "20"))

# If a sync pymysql URL was provided, prefer the async `aiomysql` driver
if DATABASE_URL and "mysql+pymysql" in DATABASE_URL:
    DATABASE_URL = DATABASE_URL.replace("mysql+pymysql", "mysql+aiomysql")
elif DATABASE_URL and DATABASE_URL.startswith("mysql://"):
    # no driver specified — use async aiomysql
    DATABASE_URL = DATABASE_URL.replace("mysql://", "mysql+aiomysql://", 1)

engine = create_async_engine(
    DATABASE_URL,
    pool_size=DB_POOL_SIZE,
    max_overflow=DB_MAX_OVERFLOW,
    pool_pre_ping=True,
    echo=False,
)

logger.info(f"database.db: resolved DATABASE_URL={DATABASE_URL}")
try:
    from config import settings as _s
    logger.info(f"config.settings.DATABASE_URL={_s.DATABASE_URL}")
    logger.info(f"config.settings.SYNC_DATABASE_URL={_s.SYNC_DATABASE_URL}")
except Exception:
    logger.info("config settings read failed or not initialized yet")

AsyncSessionFactory = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autocommit=False,
    autoflush=False,
)


class Base(DeclarativeBase):
    pass


async def get_db():
    """FastAPI dependency — yields an async DB session."""
    async with AsyncSessionFactory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


async def ensure_visitor_schema():
    """Add visitor_logs columns when upgrading an existing database."""
    columns_mysql = [
        ("username", "VARCHAR(120) NULL"),
        ("latitude", "DOUBLE NULL"),
        ("longitude", "DOUBLE NULL"),
        ("last_seen", "DATETIME NULL"),
    ]
    columns_postgres = [
        ("username", "VARCHAR(120)"),
        ("latitude", "DOUBLE PRECISION"),
        ("longitude", "DOUBLE PRECISION"),
        ("last_seen", "TIMESTAMP"),
    ]

    dialect = engine.dialect.name
    column_defs = columns_postgres if dialect == "postgresql" else columns_mysql

    async with engine.begin() as conn:
        for name, col_type in column_defs:
            try:
                if dialect == "postgresql":
                    await conn.execute(
                        text(f"ALTER TABLE visitor_logs ADD COLUMN IF NOT EXISTS {name} {col_type}")
                    )
                else:
                    await conn.execute(text(f"ALTER TABLE visitor_logs ADD COLUMN {name} {col_type}"))
            except Exception as exc:
                logger.debug("visitor_logs.%s may already exist: %s", name, exc)


async def init_db():
    """Create all tables on startup (dev mode). Use Alembic in production."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        logger.info("Database tables initialized")


async def health_check_db() -> bool:
    try:
        async with AsyncSessionFactory() as session:
            await session.execute(text("SELECT 1"))
        return True
    except Exception as e:
        logger.error(f"DB health check failed: {e}")
        return False
