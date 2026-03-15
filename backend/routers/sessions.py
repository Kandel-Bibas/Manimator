from fastapi import APIRouter, HTTPException
from sqlalchemy import select

from models.database import get_db, Session, Message, Job
from models.schemas import SessionCreate, SessionUpdate, SessionSummary, SessionDetail, MessageOut
import os

router = APIRouter(prefix="/api/sessions", tags=["sessions"])


@router.post("", status_code=201)
async def create_session(body: SessionCreate):
    async with get_db() as db:
        session = Session(title=body.title)
        db.add(session)
        await db.commit()
        await db.refresh(session)
        return {"id": session.id, "title": session.title}


@router.get("")
async def list_sessions() -> list[SessionSummary]:
    async with get_db() as db:
        result = await db.execute(
            select(Session).order_by(Session.updated_at.desc())
        )
        sessions = result.scalars().all()
        return [
            SessionSummary(
                id=s.id, title=s.title,
                created_at=s.created_at, updated_at=s.updated_at,
            )
            for s in sessions
        ]


@router.get("/{session_id}")
async def get_session_detail(session_id: str) -> SessionDetail:
    async with get_db() as db:
        result = await db.execute(select(Session).where(Session.id == session_id))
        session = result.scalar_one_or_none()
        if not session:
            raise HTTPException(status_code=404, detail="Session not found")

        msg_result = await db.execute(
            select(Message)
            .where(Message.session_id == session_id)
            .order_by(Message.created_at)
        )
        messages = msg_result.scalars().all()

        return SessionDetail(
            id=session.id,
            title=session.title,
            messages=[
                MessageOut(
                    id=m.id, role=m.role, content=m.content,
                    job_id=m.job_id, created_at=m.created_at,
                )
                for m in messages
            ],
            created_at=session.created_at,
            updated_at=session.updated_at,
        )


@router.patch("/{session_id}")
async def update_session(session_id: str, body: SessionUpdate):
    async with get_db() as db:
        result = await db.execute(select(Session).where(Session.id == session_id))
        session = result.scalar_one_or_none()
        if not session:
            raise HTTPException(status_code=404, detail="Session not found")
        session.title = body.title
        await db.commit()
        await db.refresh(session)
        return {"id": session.id, "title": session.title}


@router.delete("/{session_id}", status_code=204)
async def delete_session(session_id: str):
    async with get_db() as db:
        result = await db.execute(select(Session).where(Session.id == session_id))
        session = result.scalar_one_or_none()
        if not session:
            raise HTTPException(status_code=404, detail="Session not found")

        # Clean up video files on disk
        jobs_result = await db.execute(select(Job).where(Job.session_id == session_id))
        for job in jobs_result.scalars().all():
            if job.video_path:
                file_path = os.path.join("storage", job.video_path)
                if os.path.exists(file_path):
                    os.remove(file_path)

        await db.delete(session)
        await db.commit()
