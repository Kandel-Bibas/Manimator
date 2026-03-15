import asyncio
from fastapi import APIRouter, HTTPException, BackgroundTasks
from sqlalchemy import select

from models.database import get_db, Session, Message, Job
from models.schemas import GenerateRequest, GenerateResponse
from services.jobs import job_manager
from services.pipeline import run_pipeline

router = APIRouter(tags=["generate"])


@router.post("/api/sessions/{session_id}/generate")
async def generate_video(
    session_id: str,
    body: GenerateRequest,
    background_tasks: BackgroundTasks,
) -> GenerateResponse:
    async with get_db() as db:
        result = await db.execute(select(Session).where(Session.id == session_id))
        session = result.scalar_one_or_none()
        if not session:
            raise HTTPException(status_code=404, detail="Session not found")

        # Auto-title from first message if no title set
        if not session.title:
            session.title = body.message[:50]

        # Create user message
        user_msg = Message(
            session_id=session_id,
            role="user",
            content=body.message,
        )
        db.add(user_msg)

        # Create job
        job = Job(
            session_id=session_id,
            prompt=body.message,
            status="pending",
        )
        db.add(job)
        await db.commit()
        await db.refresh(job)

        job_id = job.id

    # Register SSE queue before launching background task
    job_manager.register(job_id)

    # Launch pipeline in background
    background_tasks.add_task(run_pipeline, job_id, session_id, body.message)

    return GenerateResponse(job_id=job_id)


@router.post("/api/jobs/{job_id}/cancel")
async def cancel_job(job_id: str):
    process = job_manager.get_process(job_id)
    if process:
        try:
            process.kill()
            await process.wait()
        except ProcessLookupError:
            pass

    async with get_db() as db:
        result = await db.execute(select(Job).where(Job.id == job_id))
        job = result.scalar_one_or_none()
        if not job:
            raise HTTPException(status_code=404, detail="Job not found")
        job.status = "cancelled"
        await db.commit()

    await job_manager.emit(job_id, {"status": "cancelled"})
    return {"status": "cancelled"}
