# backend/tests/test_videos_api.py
# Fixtures (setup_db, client) are provided by conftest.py
import pytest
from models.database import get_db, Session, Job, Tag

@pytest.fixture
async def completed_job():
    """Create a session with a completed job for testing."""
    async with get_db() as db:
        session = Session(id="test-session", title="Test")
        db.add(session)
        job = Job(
            id="test-job",
            session_id="test-session",
            prompt="draw a circle",
            status="completed",
            video_path="videos/test-job.mp4",
            code="from manim import *\nclass GeneratedScene(Scene): ...",
        )
        db.add(job)
        await db.commit()
    return "test-job"

@pytest.mark.asyncio
async def test_list_videos(client, completed_job):
    resp = await client.get("/api/videos")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] >= 1
    assert any(v["id"] == "test-job" for v in data["videos"])

@pytest.mark.asyncio
async def test_get_video_detail(client, completed_job):
    resp = await client.get("/api/videos/test-job")
    assert resp.status_code == 200
    data = resp.json()
    assert data["prompt"] == "draw a circle"
    assert data["status"] == "completed"

@pytest.mark.asyncio
async def test_add_tags(client, completed_job):
    resp = await client.post("/api/videos/test-job/tags", json={"tags": ["physics", "circle"]})
    assert resp.status_code == 200
    detail = await client.get("/api/videos/test-job")
    assert set(detail.json()["tags"]) == {"physics", "circle"}

@pytest.mark.asyncio
async def test_filter_by_tag(client, completed_job):
    await client.post("/api/videos/test-job/tags", json={"tags": ["physics"]})
    resp = await client.get("/api/videos?tag=physics")
    assert resp.status_code == 200
    assert resp.json()["total"] >= 1

    resp2 = await client.get("/api/videos?tag=nonexistent")
    assert resp2.json()["total"] == 0
