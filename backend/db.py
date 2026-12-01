import os

from sqlalchemy import create_engine
from sqlalchemy.orm import Session


def database_url():
    url = os.environ["DATABASE_URL"]
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix) :]
    if url.startswith("postgresql+psycopg://"):
        return url
    raise ValueError("DATABASE_URL must use PostgreSQL")


_engine = None


def session():
    global _engine
    if os.getenv("INTELLIOPS_PROFILE") == "free" and not os.getenv("DATABASE_URL"):
        yield None
        return
    if _engine is None:
        _engine = create_engine(database_url(), pool_pre_ping=True)
    with Session(_engine) as db:
        yield db
