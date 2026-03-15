# backend/tests/test_sessions_api.py
# Fixtures (setup_db, client) are provided by conftest.py
import pytest


@pytest.mark.asyncio
async def test_create_session(client):
    resp = await client.post("/api/sessions", json={"title": "My Session"})
    assert resp.status_code == 201
    data = resp.json()
    assert "id" in data
    assert data["title"] == "My Session"


@pytest.mark.asyncio
async def test_create_session_no_title(client):
    resp = await client.post("/api/sessions", json={})
    assert resp.status_code == 201
    data = resp.json()
    assert "id" in data


@pytest.mark.asyncio
async def test_list_sessions(client):
    await client.post("/api/sessions", json={"title": "First"})
    await client.post("/api/sessions", json={"title": "Second"})
    resp = await client.get("/api/sessions")
    assert resp.status_code == 200
    sessions = resp.json()
    assert len(sessions) >= 2


@pytest.mark.asyncio
async def test_get_session_detail(client):
    create_resp = await client.post("/api/sessions", json={"title": "Detail Test"})
    session_id = create_resp.json()["id"]
    resp = await client.get(f"/api/sessions/{session_id}")
    assert resp.status_code == 200
    assert resp.json()["title"] == "Detail Test"
    assert resp.json()["messages"] == []


@pytest.mark.asyncio
async def test_patch_session_title(client):
    create_resp = await client.post("/api/sessions", json={"title": "Old"})
    session_id = create_resp.json()["id"]
    resp = await client.patch(f"/api/sessions/{session_id}", json={"title": "New"})
    assert resp.status_code == 200
    assert resp.json()["title"] == "New"


@pytest.mark.asyncio
async def test_delete_session(client):
    create_resp = await client.post("/api/sessions", json={"title": "Delete Me"})
    session_id = create_resp.json()["id"]
    resp = await client.delete(f"/api/sessions/{session_id}")
    assert resp.status_code == 204
    get_resp = await client.get(f"/api/sessions/{session_id}")
    assert get_resp.status_code == 404
