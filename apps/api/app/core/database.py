import logging

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker, Session
from typing import Generator
from app.core.config import settings


engine_kwargs = {
    "pool_pre_ping": True,
    "pool_size": 10,
    "max_overflow": 20,
    "echo": settings.SQL_ECHO,
    "hide_parameters": True,
}

# Connection pooler / PgBouncer compatibility for psycopg3:
# disable server-side prepared statements to avoid
# `DuplicatePreparedStatement` runtime failures.
if settings.DATABASE_URL.startswith("postgresql+psycopg"):
    engine_kwargs["connect_args"] = {"prepare_threshold": None}

engine = create_engine(settings.DATABASE_URL, **engine_kwargs)
# Avoid noisy INFO SQL logs on Windows terminals with cp1252 encoding.
logging.getLogger("sqlalchemy.engine").setLevel(logging.WARNING)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    pass


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
