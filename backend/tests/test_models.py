import pytest
from sqlalchemy import inspect, select
import uuid

import models.database as db_module
from models.database import Session


async def test_tables_exist():
    async with db_module.engine.connect() as conn:
        tables = await conn.run_sync(
            lambda sync_conn: inspect(sync_conn).get_table_names()
        )
    assert "sessions" in tables
    assert "messages" in tables
    assert "jobs" in tables
    assert "tags" in tables


async def test_create_session():
    session_id = str(uuid.uuid4())
    async with db_module.get_db() as db:
        db_session = Session(id=session_id, title="Test Session")
        db.add(db_session)
        await db.commit()

    async with db_module.get_db() as db:
        result = await db.execute(select(Session).where(Session.id == session_id))
        found = result.scalar_one()
        assert found.title == "Test Session"
        assert found.created_at is not None
