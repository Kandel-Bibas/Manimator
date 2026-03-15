import pytest
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
from httpx import AsyncClient, ASGITransport

from models.database import Base, get_db as _original_get_db
from contextlib import asynccontextmanager

# In-memory test engine
test_engine = create_async_engine("sqlite+aiosqlite://", echo=False)
test_session_factory = async_sessionmaker(test_engine, expire_on_commit=False)


@asynccontextmanager
async def get_test_db():
    async with test_session_factory() as session:
        yield session


@pytest.fixture(autouse=True)
async def setup_db(monkeypatch):
    """Create tables before each test, drop after."""
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    # Patch get_db and engine everywhere
    import models.database as db_module
    monkeypatch.setattr(db_module, "engine", test_engine)
    monkeypatch.setattr(db_module, "async_session_factory", test_session_factory)
    monkeypatch.setattr(db_module, "get_db", get_test_db)

    yield

    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


@pytest.fixture
async def client():
    from main import app
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
