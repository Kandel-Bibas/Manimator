# Fixtures (setup_db, client) are provided by conftest.py
import asyncio
import json
import pytest
from httpx import AsyncClient, ASGITransport

from main import app
from services.jobs import job_manager


@pytest.mark.asyncio
async def test_sse_receives_events():
    job_id = "test-sse-job"
    queue = job_manager.register(job_id)

    await job_manager.emit(job_id, {"status": "generating"})
    await job_manager.emit(job_id, {"status": "completed", "video_url": "/api/videos/test/file"})

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        async with client.stream("GET", f"/api/events/{job_id}") as resp:
            assert resp.status_code == 200
            lines = []
            async for line in resp.aiter_lines():
                if line.startswith("data:"):
                    lines.append(json.loads(line[5:].strip()))
                if len(lines) >= 2:
                    break

    assert lines[0]["status"] == "generating"
    assert lines[1]["status"] == "completed"
    job_manager.unregister(job_id)
