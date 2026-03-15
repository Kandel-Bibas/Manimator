import os
from typing import Annotated
from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import FileResponse
from sqlalchemy import select, func, delete

from models.database import get_db, Job, Tag
from models.schemas import JobOut, VideoListResponse, TagsRequest

router = APIRouter(prefix="/api/videos", tags=["videos"])


@router.get("")
async def list_videos(
    page: int = 1,
    limit: int = 20,
    tag: Annotated[list[str] | None, Query()] = None,
) -> VideoListResponse:
    async with get_db() as db:
        query = select(Job).where(Job.status == "completed")

        if tag:
            query = query.join(Tag).where(Tag.name.in_(tag)).distinct()

        count_query = select(func.count()).select_from(query.subquery())
        total = (await db.execute(count_query)).scalar()

        query = query.order_by(Job.created_at.desc()).offset((page - 1) * limit).limit(limit)
        result = await db.execute(query)
        jobs = result.scalars().all()

        videos = []
        for job in jobs:
            tag_result = await db.execute(select(Tag.name).where(Tag.job_id == job.id))
            tag_names = [r[0] for r in tag_result.all()]
            videos.append(JobOut(
                id=job.id,
                prompt=job.prompt,
                status=job.status,
                video_url=f"/api/videos/{job.id}/file" if job.video_path else None,
                code=job.code,
                error_message=job.error_message,
                tags=tag_names,
                session_id=job.session_id,
                created_at=job.created_at,
                completed_at=job.completed_at,
            ))

        return VideoListResponse(videos=videos, total=total)


@router.get("/{job_id}")
async def get_video_detail(job_id: str) -> JobOut:
    async with get_db() as db:
        result = await db.execute(select(Job).where(Job.id == job_id))
        job = result.scalar_one_or_none()
        if not job:
            raise HTTPException(status_code=404, detail="Video not found")

        tag_result = await db.execute(select(Tag.name).where(Tag.job_id == job.id))
        tag_names = [r[0] for r in tag_result.all()]

        return JobOut(
            id=job.id,
            prompt=job.prompt,
            status=job.status,
            video_url=f"/api/videos/{job.id}/file" if job.video_path else None,
            code=job.code,
            error_message=job.error_message,
            tags=tag_names,
            session_id=job.session_id,
            created_at=job.created_at,
            completed_at=job.completed_at,
        )


@router.get("/{job_id}/file")
async def serve_video_file(job_id: str):
    async with get_db() as db:
        result = await db.execute(select(Job).where(Job.id == job_id))
        job = result.scalar_one_or_none()
        if not job or not job.video_path:
            raise HTTPException(status_code=404, detail="Video file not found")

    file_path = os.path.join("storage", job.video_path)
    if not os.path.exists(file_path):
        raise HTTPException(status_code=404, detail="Video file not found on disk")

    return FileResponse(file_path, media_type="video/mp4")


@router.post("/{job_id}/tags")
async def set_tags(job_id: str, body: TagsRequest):
    async with get_db() as db:
        result = await db.execute(select(Job).where(Job.id == job_id))
        job = result.scalar_one_or_none()
        if not job:
            raise HTTPException(status_code=404, detail="Video not found")

        await db.execute(delete(Tag).where(Tag.job_id == job_id))
        for name in body.tags:
            db.add(Tag(job_id=job_id, name=name))
        await db.commit()

    return {"status": "ok"}


@router.delete("/{job_id}", status_code=204)
async def delete_video(job_id: str):
    async with get_db() as db:
        result = await db.execute(select(Job).where(Job.id == job_id))
        job = result.scalar_one_or_none()
        if not job:
            raise HTTPException(status_code=404, detail="Video not found")

        if job.video_path:
            file_path = os.path.join("storage", job.video_path)
            if os.path.exists(file_path):
                os.remove(file_path)

        await db.delete(job)
        await db.commit()
