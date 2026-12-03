import os
from contextlib import contextmanager

from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.orm import declarative_base, sessionmaker

load_dotenv()  # reads the .env file


def _build_url() -> str:
    """Read DATABASE_URL from .env and make it SQLAlchemy-friendly."""
    url = os.getenv("DATABASE_URL", "").strip()

    # No URL set -> use a local SQLite file (only for quick demos/reviewers)
    if not url:
        return "sqlite:///library_dev.db"

    # SQLAlchemy needs the driver name in the URL
    if url.startswith("postgres://"):
        url = url.replace("postgres://", "postgresql+psycopg2://", 1)
    elif url.startswith("postgresql://"):
        url = url.replace("postgresql://", "postgresql+psycopg2://", 1)
    return url


DATABASE_URL = _build_url()
IS_POSTGRES = DATABASE_URL.startswith("postgresql")

# pool_pre_ping avoids errors from connections that went stale
engine = create_engine(DATABASE_URL, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
Base = declarative_base()


@contextmanager
def get_session():
    """Use like:  with get_session() as db: ...
    Commits if everything works, rolls back if anything fails."""
    db = SessionLocal()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def test_connection():
    """Returns (True/False, message). Never prints the password."""
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        kind = "PostgreSQL (Prisma)" if IS_POSTGRES else "SQLite (local fallback)"
        return True, f"Connected to {kind}"
    except Exception as exc:
        return False, f"Connection failed: {exc}"