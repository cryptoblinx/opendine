"""Every id column in the database is VARCHAR(36) — the migrations create them
with ``sa.String(36)``/``sa.String()``. A model that declares a Postgres
``UUID`` column instead makes SQLAlchemy bind its parameters as ``::UUID``,
and Postgres then refuses ``character varying = uuid`` at query time.

That shipped once: ``support_tickets`` 500'd on every ticket list in
production. The test suite runs on SQLite, which has no UUID type and so can
never reproduce the failure behaviourally — hence this structural check over
every mapped table.
"""

from sqlalchemy.dialects.postgresql import UUID as PG_UUID

import app.models  # noqa: F401 — registers every model on Base.metadata
from app.core.database import Base


def test_no_model_declares_a_postgres_uuid_column():
    offenders = [
        f"{table.name}.{column.name}"
        for table in Base.metadata.sorted_tables
        for column in table.columns
        if isinstance(column.type, PG_UUID)
    ]

    assert offenders == [], (
        "These columns are VARCHAR in the database but UUID in the model; "
        f"use String(36): {offenders}"
    )
