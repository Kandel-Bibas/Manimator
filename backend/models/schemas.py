from pydantic import BaseModel
from datetime import datetime


class SessionCreate(BaseModel):
    title: str | None = None


class SessionUpdate(BaseModel):
    title: str


class SessionSummary(BaseModel):
    id: str
    title: str | None
    created_at: datetime
    updated_at: datetime


class MessageOut(BaseModel):
    id: str
    role: str
    content: str
    job_id: str | None
    created_at: datetime


class SessionDetail(BaseModel):
    id: str
    title: str | None
    messages: list[MessageOut]
    created_at: datetime
    updated_at: datetime


class GenerateRequest(BaseModel):
    message: str


class GenerateResponse(BaseModel):
    job_id: str


class JobOut(BaseModel):
    id: str
    prompt: str
    status: str
    video_url: str | None = None
    code: str | None = None
    error_message: str | None = None
    tags: list[str] = []
    session_id: str
    created_at: datetime
    completed_at: datetime | None = None


class VideoListResponse(BaseModel):
    videos: list[JobOut]
    total: int


class TagsRequest(BaseModel):
    tags: list[str]


class SSEEvent(BaseModel):
    status: str
    attempt: int | None = None
    video_url: str | None = None
    error: str | None = None
    reason: str | None = None
