from datetime import datetime, timezone
from sqlalchemy import select

from config import settings
from models.database import get_db, Job, Message
from services.gemini import generate_code, build_context_messages, build_retry_messages
from services.validator import validate_code
from services.renderer import render_manim_code
from services.jobs import job_manager

ERROR_MESSAGES = {
    "syntax_error": "The generated code had a syntax error — retrying...",
    "import_violation": "The AI tried to use disallowed code — retrying...",
    "render_error": "The animation used a Manim feature incorrectly — try simplifying your description",
    "api_error": "AI service temporarily unavailable — try again in a moment",
}


async def run_pipeline(job_id: str, session_id: str, user_message: str):
    max_attempts = settings.max_retry_attempts

    # Get session context for context windowing
    last_working_code = None
    recent_messages = []
    async with get_db() as db:
        result = await db.execute(
            select(Job)
            .where(Job.session_id == session_id, Job.status == "completed")
            .order_by(Job.created_at.desc())
            .limit(1)
        )
        last_job = result.scalar_one_or_none()
        if last_job:
            last_working_code = last_job.code

        msg_result = await db.execute(
            select(Message)
            .where(Message.session_id == session_id, Message.role == "user")
            .order_by(Message.created_at.desc())
            .limit(4)
        )
        msgs = msg_result.scalars().all()
        recent_messages = [m.content for m in reversed(msgs)][:-1]

    last_code = None
    last_error = None
    last_error_type = None

    for attempt in range(1, max_attempts + 1):
        try:
            # --- GENERATING ---
            await _update_job_status(job_id, "generating", attempt)
            await job_manager.emit(job_id, {"status": "generating", "attempt": attempt})

            if attempt == 1:
                messages = build_context_messages(user_message, last_working_code, recent_messages)
            else:
                await job_manager.emit(job_id, {
                    "status": "retrying", "attempt": attempt,
                    "reason": f"{last_error_type}: {last_error}",
                })
                messages = build_retry_messages(user_message, last_error_type, last_error, last_code)

            code = await generate_code(messages)
            if not code:
                last_error_type = "api_error"
                last_error = "Gemini returned no code"
                continue

            last_code = code

            # --- VALIDATING ---
            await _update_job_status(job_id, "validating", attempt)
            await job_manager.emit(job_id, {"status": "validating"})

            is_valid, validation_error = validate_code(code)
            if not is_valid:
                last_error_type = "import_violation" if "import" in (validation_error or "").lower() else "syntax_error"
                last_error = validation_error
                continue

            # --- RENDERING ---
            await _update_job_status(job_id, "rendering", attempt)
            await job_manager.emit(job_id, {"status": "rendering"})

            def _register_process(proc):
                job_manager.store_process(job_id, proc)

            result = await render_manim_code(
                code=code, job_id=job_id, quality=settings.manim_quality,
                on_process_started=_register_process,
            )

            job_manager.remove_process(job_id)

            if result["success"]:
                # --- SUCCESS ---
                async with get_db() as db:
                    db_result = await db.execute(select(Job).where(Job.id == job_id))
                    job = db_result.scalar_one()
                    job.status = "completed"
                    job.video_path = f"videos/{job_id}.mp4"
                    job.code = code
                    job.attempts = attempt
                    job.completed_at = datetime.now(timezone.utc)

                    assistant_msg = Message(
                        session_id=session_id,
                        role="assistant",
                        content="Animation generated successfully.",
                        job_id=job_id,
                    )
                    db.add(assistant_msg)
                    await db.commit()

                await job_manager.emit(job_id, {
                    "status": "completed",
                    "video_url": f"/api/videos/{job_id}/file",
                })
                return
            else:
                last_error_type = "render_error"
                last_error = result["error"]
                continue

        except Exception as e:
            last_error_type = "render_error"
            last_error = str(e)
            continue

    # --- ALL ATTEMPTS FAILED ---
    friendly_error = ERROR_MESSAGES.get(last_error_type, "Failed to generate animation.")
    async with get_db() as db:
        db_result = await db.execute(select(Job).where(Job.id == job_id))
        job = db_result.scalar_one()
        job.status = "failed"
        job.code = last_code
        job.error_message = friendly_error
        job.attempts = max_attempts

        assistant_msg = Message(
            session_id=session_id,
            role="assistant",
            content=friendly_error,
            job_id=job_id,
        )
        db.add(assistant_msg)
        await db.commit()

    await job_manager.emit(job_id, {"status": "failed", "error": friendly_error})


async def _update_job_status(job_id: str, status: str, attempt: int):
    async with get_db() as db:
        result = await db.execute(select(Job).where(Job.id == job_id))
        job = result.scalar_one()
        job.status = status
        job.attempts = attempt
        await db.commit()
