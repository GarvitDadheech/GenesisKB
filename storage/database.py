"""SQLite database engine and session management via SQLModel."""

import logging
import os
from contextlib import contextmanager
from typing import Generator

from sqlmodel import Session, SQLModel, create_engine

logger = logging.getLogger(__name__)

_engine = None


def get_engine():
    global _engine
    if _engine is None:
        database_url = os.getenv("DATABASE_URL", "sqlite:///./data/results.db")
        os.makedirs("data", exist_ok=True)
        _engine = create_engine(
            database_url,
            echo=False,
            connect_args={"check_same_thread": False} if "sqlite" in database_url else {},
        )
        logger.info(f"Database engine created: {database_url}")
    return _engine


def init_db():
    """Create all tables defined in SQLModel models."""
    from storage.models import (  # noqa: F401 — register models
        Conference,
        ReferenceTranscript,
        Summary,
        Transcript,
        Video,
    )

    engine = get_engine()
    SQLModel.metadata.create_all(engine)
    logger.info("Database tables created successfully.")


@contextmanager
def get_session() -> Generator[Session, None, None]:
    engine = get_engine()
    with Session(engine) as session:
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
