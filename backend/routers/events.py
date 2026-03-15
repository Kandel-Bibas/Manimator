import asyncio
import json
from fastapi import APIRouter
from fastapi.responses import StreamingResponse

from services.jobs import job_manager

router = APIRouter(tags=["events"])

TERMINAL_STATUSES = {"completed", "failed", "cancelled"}


@router.get("/api/events/{job_id}")
async def stream_events(job_id: str):
    queue = job_manager.get_queue(job_id)

    async def event_generator():
        if not queue:
            yield f"data: {json.dumps({'status': 'error', 'error': 'Job not found'})}\n\n"
            return

        while True:
            try:
                event = await asyncio.wait_for(queue.get(), timeout=30.0)
                yield f"data: {json.dumps(event)}\n\n"
                if event.get("status") in TERMINAL_STATUSES:
                    break
            except asyncio.TimeoutError:
                yield ": keepalive\n\n"

        job_manager.unregister(job_id)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
