# Fixtures (setup_db, client) are provided by conftest.py
import pytest
from unittest.mock import patch, AsyncMock


@pytest.fixture
async def session_id(client):
    resp = await client.post("/api/sessions", json={"title": "Test"})
    return resp.json()["id"]


@pytest.mark.asyncio
async def test_generate_returns_job_id(client, session_id):
    with patch("routers.generate.run_pipeline", new_callable=AsyncMock):
        resp = await client.post(
            f"/api/sessions/{session_id}/generate",
            json={"message": "draw a circle"},
        )
    assert resp.status_code == 200
    data = resp.json()
    assert "job_id" in data


@pytest.mark.asyncio
async def test_generate_creates_user_message(client, session_id):
    with patch("routers.generate.run_pipeline", new_callable=AsyncMock):
        await client.post(
            f"/api/sessions/{session_id}/generate",
            json={"message": "draw a sine wave"},
        )
    resp = await client.get(f"/api/sessions/{session_id}")
    messages = resp.json()["messages"]
    assert len(messages) >= 1
    assert messages[0]["role"] == "user"
    assert messages[0]["content"] == "draw a sine wave"


@pytest.mark.asyncio
async def test_generate_404_bad_session(client):
    resp = await client.post(
        "/api/sessions/nonexistent/generate",
        json={"message": "draw a circle"},
    )
    assert resp.status_code == 404
