# Manimator v2 Implementation Plan

> **For agentic workers:** REQUIRED: Use superpowers:subagent-driven-development (if subagents available) or superpowers:executing-plans to implement this plan. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Migrate Manimator from Flask+OpenAI to FastAPI+Gemini 3.1 with a conversational chat interface, persistent history, SSE progress, and video gallery.

**Architecture:** FastAPI backend with modular routers/services, SQLite via async SQLAlchemy, Gemini 3.1 via google-genai SDK. Vite + React + TypeScript + Tailwind frontend with chat-based UX and gallery page. SSE for live progress via asyncio.Queue per job.

**Tech Stack:** FastAPI, google-genai, SQLAlchemy + aiosqlite, pydantic-settings, Vite, React 18, TypeScript, Tailwind CSS, Axios, React Router

**Spec:** `docs/superpowers/specs/2026-03-14-manimator-v2-design.md`

---

## Chunk 1: Backend Foundation

### Task 1: Project scaffolding and configuration

**Files:**
- Create: `backend/config.py`
- Create: `backend/.env`
- Create: `backend/.env.example`
- Create: `backend/requirements.txt`
- Create: `backend/main.py`
- Modify: `.gitignore`

- [ ] **Step 1: Create backend directory and requirements.txt**

```
backend/
```

```txt
# backend/requirements.txt
fastapi==0.115.6
uvicorn[standard]==0.34.0
sqlalchemy[asyncio]==2.0.36
aiosqlite==0.20.0
pydantic-settings==2.7.0
google-genai==1.5.0
python-multipart==0.0.18
pytest==8.3.4
pytest-asyncio==0.24.0
httpx==0.27.2
```

Note: `manim` must be installed separately (`pip install manim`). It is a system dependency.

- [ ] **Step 2: Create config.py with pydantic-settings**

```python
# backend/config.py
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    gemini_api_key: str
    gemini_model: str = "gemini-3.1"
    database_url: str = "sqlite+aiosqlite:///storage/manimator.db"
    manim_quality: str = "m"
    max_retry_attempts: int = 3
    cors_origins: list[str] = ["http://localhost:5173"]

    model_config = {"env_file": ".env"}

settings = Settings()
```

- [ ] **Step 3: Create .env and .env.example**

```env
# backend/.env.example
GEMINI_API_KEY=your-key-here
DATABASE_URL=sqlite+aiosqlite:///storage/manimator.db
MANIM_QUALITY=m
MAX_RETRY_ATTEMPTS=3
CORS_ORIGINS=http://localhost:5173
```

Copy `.env.example` to `.env` and fill in real `GEMINI_API_KEY`.

- [ ] **Step 4: Create main.py with FastAPI app shell**

```python
# backend/main.py
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from config import settings
from models.database import init_db

@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    yield

app = FastAPI(title="Manimator", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
```

- [ ] **Step 5: Update .gitignore**

Add to root `.gitignore`:
```
backend/.env
backend/storage/
media/
static/
codes/
__pycache__/
*.pyc
```

- [ ] **Step 6: Install dependencies and verify server starts**

Run:
```bash
cd backend && pip install -r requirements.txt
```

(Server won't fully start yet — `models.database` doesn't exist. That's Task 2.)

---

### Task 2: Database models and initialization

**Files:**
- Create: `backend/models/__init__.py`
- Create: `backend/models/database.py`
- Create: `backend/models/schemas.py`
- Create: `backend/tests/__init__.py`
- Create: `backend/tests/conftest.py`
- Create: `backend/tests/test_models.py`

- [ ] **Step 1: Create conftest.py with in-memory test database**

All tests use an in-memory SQLite database to avoid touching production data.

```python
# backend/tests/conftest.py
import pytest
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
from httpx import AsyncClient, ASGITransport

from models.database import Base, get_db as _original_get_db
from contextlib import asynccontextmanager

# In-memory test engine
test_engine = create_async_engine("sqlite+aiosqlite://", echo=False)
test_session_factory = async_sessionmaker(test_engine, expire_on_commit=False)


@asynccontextmanager
async def get_test_db():
    async with test_session_factory() as session:
        yield session


@pytest.fixture(autouse=True)
async def setup_db(monkeypatch):
    """Create tables before each test, drop after."""
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    # Patch get_db and engine everywhere
    import models.database as db_module
    monkeypatch.setattr(db_module, "engine", test_engine)
    monkeypatch.setattr(db_module, "async_session_factory", test_session_factory)
    monkeypatch.setattr(db_module, "get_db", get_test_db)

    yield

    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


@pytest.fixture
async def client():
    from main import app
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
```

- [ ] **Step 2: Write failing test for database models**

```python
# backend/tests/test_models.py
import pytest
from sqlalchemy import inspect, select
import uuid

from models.database import Session, get_db


@pytest.mark.asyncio
async def test_tables_exist():
    """Verify all expected tables are created."""
    import models.database as db_module
    async with db_module.engine.connect() as conn:
        tables = await conn.run_sync(
            lambda sync_conn: inspect(sync_conn).get_table_names()
        )
    assert "sessions" in tables
    assert "messages" in tables
    assert "jobs" in tables
    assert "tags" in tables


@pytest.mark.asyncio
async def test_create_session():
    session_id = str(uuid.uuid4())
    async with get_db() as db:
        db_session = Session(id=session_id, title="Test Session")
        db.add(db_session)
        await db.commit()

    async with get_db() as db:
        result = await db.execute(select(Session).where(Session.id == session_id))
        found = result.scalar_one()
        assert found.title == "Test Session"
        assert found.created_at is not None
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend && python -m pytest tests/test_models.py -v`
Expected: FAIL — `models.database` not found

- [ ] **Step 3: Create database.py with SQLAlchemy models**

```python
# backend/models/__init__.py
```

```python
# backend/models/database.py
import uuid
from datetime import datetime, timezone
from contextlib import asynccontextmanager

from sqlalchemy import String, Text, Integer, DateTime, ForeignKey, Index
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession

from config import settings

engine = create_async_engine(settings.database_url, echo=False)
async_session_factory = async_sessionmaker(engine, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


class Session(Base):
    __tablename__ = "sessions"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    title: Mapped[str] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    messages: Mapped[list["Message"]] = relationship(back_populates="session", cascade="all, delete-orphan")
    jobs: Mapped[list["Job"]] = relationship(back_populates="session", cascade="all, delete-orphan")


class Message(Base):
    __tablename__ = "messages"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    session_id: Mapped[str] = mapped_column(String, ForeignKey("sessions.id"), nullable=False)
    role: Mapped[str] = mapped_column(String, nullable=False)  # 'user' | 'assistant'
    content: Mapped[str] = mapped_column(Text, nullable=False)
    job_id: Mapped[str | None] = mapped_column(String, ForeignKey("jobs.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))

    session: Mapped["Session"] = relationship(back_populates="messages")

    __table_args__ = (Index("ix_messages_session_id", "session_id"),)


class Job(Base):
    __tablename__ = "jobs"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    session_id: Mapped[str] = mapped_column(String, ForeignKey("sessions.id"), nullable=False)
    prompt: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String, nullable=False, default="pending")
    video_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    code: Mapped[str | None] = mapped_column(Text, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    session: Mapped["Session"] = relationship(back_populates="jobs")
    tags: Mapped[list["Tag"]] = relationship(back_populates="job", cascade="all, delete-orphan")

    __table_args__ = (Index("ix_jobs_session_id", "session_id"),)


class Tag(Base):
    __tablename__ = "tags"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    job_id: Mapped[str] = mapped_column(String, ForeignKey("jobs.id"), nullable=False)
    name: Mapped[str] = mapped_column(String, nullable=False)

    job: Mapped["Job"] = relationship(back_populates="tags")

    __table_args__ = (Index("ix_tags_job_id", "job_id"),)


async def init_db():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


@asynccontextmanager
async def get_db() -> AsyncSession:
    async with async_session_factory() as session:
        yield session
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd backend && python -m pytest tests/test_models.py -v`
Expected: PASS

- [ ] **Step 5: Create Pydantic schemas**

```python
# backend/models/schemas.py
from pydantic import BaseModel
from datetime import datetime


# --- Sessions ---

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


# --- Generate ---

class GenerateRequest(BaseModel):
    message: str

class GenerateResponse(BaseModel):
    job_id: str


# --- Jobs / Videos ---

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


# --- SSE Events ---

class SSEEvent(BaseModel):
    status: str
    attempt: int | None = None
    video_url: str | None = None
    error: str | None = None
    reason: str | None = None
```

- [ ] **Step 6: Verify server starts**

Run: `cd backend && python main.py`
Expected: Uvicorn starts on port 8000, no errors. `storage/manimator.db` is created.

---

### Task 3: Validator service (import allowlist)

**Files:**
- Create: `backend/services/__init__.py`
- Create: `backend/services/validator.py`
- Create: `backend/tests/test_validator.py`

- [ ] **Step 1: Write failing tests for the validator**

```python
# backend/tests/test_validator.py
from services.validator import validate_code


def test_valid_manim_code():
    code = """
from manim import *
import numpy as np

class GeneratedScene(Scene):
    def construct(self):
        circle = Circle()
        self.play(Create(circle))
"""
    is_valid, error = validate_code(code)
    assert is_valid is True
    assert error is None


def test_rejects_os_import():
    code = """
import os
from manim import *

class GeneratedScene(Scene):
    def construct(self):
        os.system("rm -rf /")
"""
    is_valid, error = validate_code(code)
    assert is_valid is False
    assert "os" in error


def test_rejects_subprocess_import():
    code = """
from subprocess import run
from manim import *

class GeneratedScene(Scene):
    def construct(self):
        run(["ls"])
"""
    is_valid, error = validate_code(code)
    assert is_valid is False
    assert "subprocess" in error


def test_rejects_syntax_error():
    code = "def foo(:"
    is_valid, error = validate_code(code)
    assert is_valid is False
    assert "Syntax" in error


def test_allows_math_import():
    code = """
import math
from manim import *

class GeneratedScene(Scene):
    def construct(self):
        val = math.pi
"""
    is_valid, error = validate_code(code)
    assert is_valid is True


def test_allows_colour_import():
    code = """
from colour import Color
from manim import *

class GeneratedScene(Scene):
    def construct(self):
        pass
"""
    is_valid, error = validate_code(code)
    assert is_valid is True


def test_rejects_from_os_path():
    code = """
from os.path import join
from manim import *

class GeneratedScene(Scene):
    def construct(self):
        pass
"""
    is_valid, error = validate_code(code)
    assert is_valid is False
    assert "os" in error
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend && python -m pytest tests/test_validator.py -v`
Expected: FAIL — `services.validator` not found

- [ ] **Step 3: Implement the validator**

```python
# backend/services/__init__.py
```

```python
# backend/services/validator.py
import ast

ALLOWED_MODULES = {"manim", "numpy", "math", "colour"}


def validate_code(code: str) -> tuple[bool, str | None]:
    """Validate generated Manim code for syntax and import safety.

    Returns (is_valid, error_message). error_message is None if valid.
    """
    # Step 1: Syntax check
    try:
        tree = ast.parse(code)
    except SyntaxError as e:
        return False, f"Syntax error: {e.msg} (line {e.lineno})"

    # Step 2: Import allowlist check
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                root_module = alias.name.split(".")[0]
                if root_module not in ALLOWED_MODULES:
                    return False, f"Disallowed import: '{alias.name}'. Only {ALLOWED_MODULES} are allowed."
        elif isinstance(node, ast.ImportFrom):
            if node.module:
                root_module = node.module.split(".")[0]
                if root_module not in ALLOWED_MODULES:
                    return False, f"Disallowed import: 'from {node.module}'. Only {ALLOWED_MODULES} are allowed."

    return True, None
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd backend && python -m pytest tests/test_validator.py -v`
Expected: All 7 tests PASS

---

### Task 4: Renderer service (async Manim subprocess)

**Files:**
- Create: `backend/services/renderer.py`
- Create: `backend/tests/test_renderer.py`

- [ ] **Step 1: Write failing tests for the renderer**

```python
# backend/tests/test_renderer.py
import asyncio
import os
import pytest
from unittest.mock import AsyncMock, patch, MagicMock

from services.renderer import render_manim_code


@pytest.mark.asyncio
async def test_render_creates_video_file(tmp_path):
    """Integration test — requires manim installed."""
    code = """
from manim import *

class GeneratedScene(Scene):
    def construct(self):
        circle = Circle()
        self.play(Create(circle))
"""
    video_dir = tmp_path / "videos"
    code_dir = tmp_path / "codes"
    video_dir.mkdir()
    code_dir.mkdir()

    result = await render_manim_code(
        code=code,
        job_id="test-123",
        code_dir=str(code_dir),
        video_dir=str(video_dir),
        quality="l",  # low quality for fast test
    )

    assert result["success"] is True
    assert os.path.exists(result["video_path"])
    assert result["video_path"].endswith(".mp4")


@pytest.mark.asyncio
async def test_render_returns_error_on_bad_code(tmp_path):
    code = """
from manim import *

class GeneratedScene(Scene):
    def construct(self):
        self.play(Create(NonExistentThing()))
"""
    video_dir = tmp_path / "videos"
    code_dir = tmp_path / "codes"
    video_dir.mkdir()
    code_dir.mkdir()

    result = await render_manim_code(
        code=code,
        job_id="test-bad",
        code_dir=str(code_dir),
        video_dir=str(video_dir),
        quality="l",
    )

    assert result["success"] is False
    assert result["error"] is not None
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend && python -m pytest tests/test_renderer.py -v`
Expected: FAIL — `services.renderer` not found

- [ ] **Step 3: Implement the renderer**

```python
# backend/services/renderer.py
import asyncio
import os
import shutil
import glob


async def render_manim_code(
    code: str,
    job_id: str,
    code_dir: str = "storage/codes",
    video_dir: str = "storage/videos",
    quality: str = "m",
    on_process_started=None,
) -> dict:
    """Render Manim code to video asynchronously.

    Args:
        on_process_started: Optional callback(process) called after subprocess is created,
            before awaiting completion. Used to register the process for cancellation.

    Returns dict with keys: success, video_path (if success), error (if failure), stderr.
    """
    os.makedirs(code_dir, exist_ok=True)
    os.makedirs(video_dir, exist_ok=True)

    scene_file = os.path.join(code_dir, f"scene_{job_id}.py")
    with open(scene_file, "w") as f:
        f.write(code)

    process = await asyncio.create_subprocess_exec(
        "manim", scene_file, "GeneratedScene", f"-q{quality}",
        "--disable_caching",
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )

    # Register process for cancellation before awaiting
    if on_process_started:
        on_process_started(process)

    stdout, stderr = await process.communicate()

    if process.returncode != 0:
        # Clean up code file
        _safe_remove(scene_file)
        return {
            "success": False,
            "video_path": None,
            "error": stderr.decode().strip(),
            "stderr": stderr.decode().strip(),
        }

    # Find the rendered video in manim's output tree
    scene_name = os.path.splitext(os.path.basename(scene_file))[0]
    quality_map = {"l": "480p15", "m": "720p30", "h": "1080p60"}
    quality_dir = quality_map.get(quality, "720p30")

    pattern = os.path.join("media", "videos", scene_name, quality_dir, "*.mp4")
    mp4_files = glob.glob(pattern)

    if not mp4_files:
        _safe_remove(scene_file)
        return {
            "success": False,
            "video_path": None,
            "error": "Render completed but no video file found.",
            "stderr": stderr.decode().strip(),
        }

    # Move video to deterministic output path
    output_path = os.path.join(video_dir, f"{job_id}.mp4")
    shutil.move(mp4_files[0], output_path)

    # Clean up intermediates
    _safe_remove(scene_file)
    media_scene_dir = os.path.join("media", "videos", scene_name)
    if os.path.isdir(media_scene_dir):
        shutil.rmtree(media_scene_dir, ignore_errors=True)

    return {
        "success": True,
        "video_path": output_path,
        "error": None,
        "stderr": stderr.decode().strip(),
    }


async def cancel_render(process: asyncio.subprocess.Process):
    """Kill a running Manim subprocess."""
    try:
        process.kill()
        await process.wait()
    except ProcessLookupError:
        pass


def _safe_remove(path: str):
    try:
        os.remove(path)
    except OSError:
        pass
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd backend && python -m pytest tests/test_renderer.py -v`
Expected: Both tests PASS (requires `manim` installed)

---

### Task 5: Gemini service (LLM integration + context windowing)

**Files:**
- Create: `backend/services/gemini.py`
- Create: `backend/tests/test_gemini.py`

- [ ] **Step 1: Write failing tests for gemini service**

```python
# backend/tests/test_gemini.py
from services.gemini import extract_code_from_response, build_context_messages

def test_extract_code_from_python_fences():
    response = """Here's the code:

```python
from manim import *

class GeneratedScene(Scene):
    def construct(self):
        circle = Circle()
        self.play(Create(circle))
```

This will create a circle animation."""
    code = extract_code_from_response(response)
    assert "class GeneratedScene" in code
    assert "Create(circle)" in code


def test_extract_code_from_generic_fences():
    response = """```
from manim import *
class GeneratedScene(Scene):
    def construct(self):
        pass
```"""
    code = extract_code_from_response(response)
    assert "class GeneratedScene" in code


def test_extract_code_no_fences():
    response = """from manim import *
class GeneratedScene(Scene):
    def construct(self):
        pass"""
    code = extract_code_from_response(response)
    assert "class GeneratedScene" in code


def test_build_context_first_message():
    messages = build_context_messages(
        user_message="draw a sine wave",
        last_working_code=None,
        recent_messages=[],
    )
    # Should have system prompt + user message
    assert len(messages) >= 2
    assert messages[0]["role"] == "system"
    assert "Manim" in messages[0]["content"]
    assert messages[-1]["role"] == "user"
    assert "sine wave" in messages[-1]["content"]


def test_build_context_with_prior_code():
    prior_code = "from manim import *\nclass GeneratedScene(Scene): ..."
    messages = build_context_messages(
        user_message="make it red",
        last_working_code=prior_code,
        recent_messages=["draw a circle"],
    )
    # System prompt should include the prior code
    system_content = messages[0]["content"]
    assert prior_code in system_content or any(
        prior_code in m["content"] for m in messages
    )


def test_build_retry_context():
    from services.gemini import build_retry_messages

    messages = build_retry_messages(
        original_prompt="draw a sine wave",
        error_type="render_error",
        error_message="NameError: name 'NumberPlane' is not defined",
        last_code="from manim import *\nclass GeneratedScene...",
    )
    assert any("render_error" in m["content"] for m in messages)
    assert any("NumberPlane" in m["content"] for m in messages)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend && python -m pytest tests/test_gemini.py -v`
Expected: FAIL — `services.gemini` not found

- [ ] **Step 3: Implement the gemini service**

```python
# backend/services/gemini.py
import re
from google import genai

from config import settings

client = genai.Client(api_key=settings.gemini_api_key)

SYSTEM_PROMPT = """You are a Manim expert using Manim Community version 0.18.1. You generate Manim Python scripts that visualize user descriptions.

Requirements:
- Include all necessary imports.
- Define a Scene subclass called 'GeneratedScene'.
- Use methods and classes compatible with Manim Community v0.18.1.
- Include animations using 'self.play()' with appropriate animation functions (Create, Transform, FadeIn, FadeOut, Write, etc.).
- Use axes.plot() instead of the deprecated get_graph().
- The code must be executable without errors.
- Provide only the code between triple backticks.

Example output format:
```python
from manim import *

class GeneratedScene(Scene):
    def construct(self):
        circle = Circle(color=BLUE)
        self.play(Create(circle))
        self.wait()
```"""


def extract_code_from_response(response_content: str) -> str:
    """Extract Python code from markdown fences in LLM response."""
    # Try ```python blocks first
    code_blocks = re.findall(r"```python(.*?)```", response_content, re.DOTALL)
    if code_blocks:
        return code_blocks[0].strip()

    # Try generic ``` blocks
    code_blocks = re.findall(r"```(.*?)```", response_content, re.DOTALL)
    if code_blocks:
        return code_blocks[0].strip()

    # Return as-is if no fences
    return response_content.strip()


def build_context_messages(
    user_message: str,
    last_working_code: str | None,
    recent_messages: list[str],
) -> list[dict]:
    """Build the message list for Gemini, with context windowing."""
    system_content = SYSTEM_PROMPT
    if last_working_code:
        system_content += f"\n\nThe current working Manim code that the user wants to modify:\n```python\n{last_working_code}\n```\nModify this code based on the user's new request. Keep everything that isn't being changed."

    messages = [{"role": "system", "content": system_content}]

    # Add recent conversation context (last 2-3 messages)
    for msg in recent_messages[-3:]:
        messages.append({"role": "user", "content": msg})

    messages.append({"role": "user", "content": user_message})
    return messages


def build_retry_messages(
    original_prompt: str,
    error_type: str,
    error_message: str,
    last_code: str,
) -> list[dict]:
    """Build structured retry messages for Gemini after a pipeline failure."""
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    messages.append({
        "role": "user",
        "content": f"""The previous code generation attempt failed.

Error type: {error_type}
Error message: {error_message}

The code that caused the error:
```python
{last_code}
```

Original request: {original_prompt}

Please generate a corrected Manim script that fixes this error and fulfills the original request. Only use imports from: manim, numpy, math, colour.""",
    })
    return messages


def _call_gemini_sync(messages: list[dict]) -> str:
    """Synchronous Gemini call — run via asyncio.to_thread to avoid blocking the event loop."""
    system_instruction = None
    contents = []
    for msg in messages:
        if msg["role"] == "system":
            system_instruction = msg["content"]
        else:
            contents.append({"role": msg["role"], "parts": [{"text": msg["content"]}]})

    response = client.models.generate_content(
        model=settings.gemini_model,
        contents=contents,
        config={
            "system_instruction": system_instruction,
            "temperature": 0,
        },
    )
    return response.text


async def generate_code(messages: list[dict]) -> str | None:
    """Call Gemini to generate Manim code without blocking the event loop.

    Accepts messages in [{"role": ..., "content": ...}] format.
    Returns extracted code string or None on failure.
    """
    try:
        import asyncio
        raw_response = await asyncio.to_thread(_call_gemini_sync, messages)
        return extract_code_from_response(raw_response)
    except Exception as e:
        print(f"Gemini API Error: {e}")
        return None
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd backend && python -m pytest tests/test_gemini.py -v`
Expected: All 6 tests PASS (these test pure functions, not the API call)

---

### Task 6: Job service (orchestration + SSE queue)

**Files:**
- Create: `backend/services/jobs.py`
- Create: `backend/tests/test_jobs.py`

- [ ] **Step 1: Write failing tests for job service**

```python
# backend/tests/test_jobs.py
import asyncio
import pytest

from services.jobs import JobManager, job_manager


def test_job_manager_register_and_get_queue():
    manager = JobManager()
    queue = manager.register("job-1")
    assert queue is not None
    assert manager.get_queue("job-1") is queue


def test_job_manager_unregister():
    manager = JobManager()
    manager.register("job-2")
    manager.unregister("job-2")
    assert manager.get_queue("job-2") is None


@pytest.mark.asyncio
async def test_emit_sends_to_queue():
    manager = JobManager()
    queue = manager.register("job-3")
    await manager.emit("job-3", {"status": "generating"})
    event = queue.get_nowait()
    assert event["status"] == "generating"


def test_store_and_get_process():
    manager = JobManager()
    mock_process = "fake-process"
    manager.store_process("job-4", mock_process)
    assert manager.get_process("job-4") is mock_process
    manager.remove_process("job-4")
    assert manager.get_process("job-4") is None
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend && python -m pytest tests/test_jobs.py -v`
Expected: FAIL — `services.jobs` not found

- [ ] **Step 3: Implement job manager**

```python
# backend/services/jobs.py
import asyncio
from typing import Any


class JobManager:
    """Manages per-job SSE queues and running processes."""

    def __init__(self):
        self._queues: dict[str, asyncio.Queue] = {}
        self._processes: dict[str, asyncio.subprocess.Process] = {}

    def register(self, job_id: str) -> asyncio.Queue:
        queue = asyncio.Queue()
        self._queues[job_id] = queue
        return queue

    def unregister(self, job_id: str):
        self._queues.pop(job_id, None)

    def get_queue(self, job_id: str) -> asyncio.Queue | None:
        return self._queues.get(job_id)

    async def emit(self, job_id: str, event: dict[str, Any]):
        queue = self._queues.get(job_id)
        if queue:
            await queue.put(event)

    def store_process(self, job_id: str, process):
        self._processes[job_id] = process

    def remove_process(self, job_id: str):
        self._processes.pop(job_id, None)

    def get_process(self, job_id: str):
        return self._processes.get(job_id)


# Global singleton
job_manager = JobManager()
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd backend && python -m pytest tests/test_jobs.py -v`
Expected: All 4 tests PASS

---

## Chunk 2: Backend API Routes

### Task 7: Session CRUD routes

**Files:**
- Create: `backend/routers/__init__.py`
- Create: `backend/routers/sessions.py`
- Create: `backend/tests/test_sessions_api.py`

- [ ] **Step 1: Write failing tests for session endpoints**

```python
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
async def test_get_db_detail(client):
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend && python -m pytest tests/test_sessions_api.py -v`
Expected: FAIL — 404 on all routes

- [ ] **Step 3: Implement session routes**

```python
# backend/routers/__init__.py
```

```python
# backend/routers/sessions.py
from fastapi import APIRouter, HTTPException
from sqlalchemy import select

from models.database import get_db, Session, Message
from models.schemas import SessionCreate, SessionUpdate, SessionSummary, SessionDetail, MessageOut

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
async def get_db_detail(session_id: str) -> SessionDetail:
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
    import os
    from models.database import Job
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
```

- [ ] **Step 4: Register router in main.py**

Add to `backend/main.py`:
```python
from routers.sessions import router as sessions_router
app.include_router(sessions_router)
```

- [ ] **Step 5: Run test to verify it passes**

Run: `cd backend && python -m pytest tests/test_sessions_api.py -v`
Expected: All 6 tests PASS

---

### Task 8: Generate route + pipeline orchestration

**Files:**
- Create: `backend/routers/generate.py`
- Create: `backend/services/pipeline.py`
- Create: `backend/tests/test_generate_api.py`

- [ ] **Step 1: Write failing tests for generate endpoint**

```python
# backend/tests/test_generate_api.py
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend && python -m pytest tests/test_generate_api.py -v`
Expected: FAIL — 404 on routes

- [ ] **Step 3: Implement generate route**

```python
# backend/routers/generate.py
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
```

- [ ] **Step 4: Implement pipeline orchestration**

```python
# backend/services/pipeline.py
from datetime import datetime, timezone

from sqlalchemy import select

from config import settings
from models.database import get_db, Job, Message
from services.gemini import generate_code, build_context_messages, build_retry_messages, extract_code_from_response
from services.validator import validate_code
from services.renderer import render_manim_code
from services.jobs import job_manager

# User-friendly error messages
ERROR_MESSAGES = {
    "syntax_error": "The generated code had a syntax error — retrying...",
    "import_violation": "The AI tried to use disallowed code — retrying...",
    "render_error": "The animation used a Manim feature incorrectly — try simplifying your description",
    "api_error": "AI service temporarily unavailable — try again in a moment",
}


async def run_pipeline(job_id: str, session_id: str, user_message: str):
    """Run the full generation pipeline: generate → validate → render, with retries."""
    max_attempts = settings.max_retry_attempts

    # Get session context for context windowing
    last_working_code = None
    recent_messages = []
    async with get_db() as db:
        # Find last successful job in this session for its code
        from sqlalchemy import select
        result = await db.execute(
            select(Job)
            .where(Job.session_id == session_id, Job.status == "completed")
            .order_by(Job.created_at.desc())
            .limit(1)
        )
        last_job = result.scalar_one_or_none()
        if last_job:
            last_working_code = last_job.code

        # Get recent user messages
        msg_result = await db.execute(
            select(Message)
            .where(Message.session_id == session_id, Message.role == "user")
            .order_by(Message.created_at.desc())
            .limit(4)  # current + 3 prior
        )
        msgs = msg_result.scalars().all()
        recent_messages = [m.content for m in reversed(msgs)][:-1]  # exclude current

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

                    # Create assistant message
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
```

- [ ] **Step 5: Register router in main.py**

Add to `backend/main.py`:
```python
from routers.generate import router as generate_router
app.include_router(generate_router)
```

- [ ] **Step 6: Run tests to verify**

Run: `cd backend && python -m pytest tests/test_generate_api.py -v`
Expected: All 3 tests PASS

---

### Task 9: SSE events route

**Files:**
- Create: `backend/routers/events.py`
- Create: `backend/tests/test_events_api.py`

- [ ] **Step 1: Write failing test for SSE endpoint**

```python
# backend/tests/test_events_api.py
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

    # Push events before connecting (they'll be in the queue)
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend && python -m pytest tests/test_events_api.py -v`
Expected: FAIL — 404

- [ ] **Step 3: Implement SSE route**

```python
# backend/routers/events.py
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
                # Send keepalive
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
```

- [ ] **Step 4: Register router in main.py**

Add to `backend/main.py`:
```python
from routers.events import router as events_router
app.include_router(events_router)
```

- [ ] **Step 5: Run test to verify it passes**

Run: `cd backend && python -m pytest tests/test_events_api.py -v`
Expected: PASS

---

### Task 10: Videos/gallery routes

**Files:**
- Create: `backend/routers/videos.py`
- Create: `backend/tests/test_videos_api.py`

- [ ] **Step 1: Write failing tests for video endpoints**

```python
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend && python -m pytest tests/test_videos_api.py -v`
Expected: FAIL — 404

- [ ] **Step 3: Implement video routes**

```python
# backend/routers/videos.py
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

        # Count total
        count_query = select(func.count()).select_from(query.subquery())
        total = (await db.execute(count_query)).scalar()

        # Fetch page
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

        # Replace all tags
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

        # Delete file
        if job.video_path:
            file_path = os.path.join("storage", job.video_path)
            if os.path.exists(file_path):
                os.remove(file_path)

        await db.delete(job)
        await db.commit()
```

- [ ] **Step 4: Register router in main.py**

Add to `backend/main.py`:
```python
from routers.videos import router as videos_router
app.include_router(videos_router)
```

- [ ] **Step 5: Run tests to verify**

Run: `cd backend && python -m pytest tests/test_videos_api.py -v`
Expected: All 4 tests PASS

- [ ] **Step 6: Run full backend test suite**

Run: `cd backend && python -m pytest tests/ -v`
Expected: All tests PASS

---

## Chunk 3: Frontend

### Task 11: Vite + React + TypeScript + Tailwind scaffolding

**Files:**
- Create: `frontend/` (entire scaffold)
- Delete: `manim-video-generator/` (old CRA app — delete after frontend is working)

- [ ] **Step 1: Scaffold Vite project**

Run:
```bash
cd /Users/bibas/personal/manimator
npm create vite@latest frontend -- --template react-ts
cd frontend
npm install
npm install -D tailwindcss @tailwindcss/vite
npm install axios react-router-dom lucide-react
```

- [ ] **Step 2: Configure Tailwind**

Replace `frontend/src/index.css`:
```css
@import "tailwindcss";
```

Add Tailwind plugin to `frontend/vite.config.ts`:
```typescript
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    port: 5173,
    proxy: {
      '/api': 'http://localhost:8000',
    },
  },
})
```

- [ ] **Step 3: Set up API client and types**

```typescript
// frontend/src/types/index.ts
export interface SessionSummary {
  id: string
  title: string | null
  created_at: string
  updated_at: string
}

export interface Message {
  id: string
  role: 'user' | 'assistant'
  content: string
  job_id: string | null
  created_at: string
}

export interface SessionDetail {
  id: string
  title: string | null
  messages: Message[]
  created_at: string
  updated_at: string
}

export interface JobOut {
  id: string
  prompt: string
  status: string
  video_url: string | null
  code: string | null
  error_message: string | null
  tags: string[]
  session_id: string
  created_at: string
  completed_at: string | null
}

export interface SSEEvent {
  status: string
  attempt?: number
  video_url?: string
  error?: string
  reason?: string
}
```

```typescript
// frontend/src/api/client.ts
import axios from 'axios'

const api = axios.create({
  baseURL: '/api',
})

export default api
```

- [ ] **Step 4: Set up routing in App.tsx**

```tsx
// frontend/src/App.tsx
import { BrowserRouter, Routes, Route } from 'react-router-dom'
import Chat from './pages/Chat'
import Gallery from './pages/Gallery'

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<Chat />} />
        <Route path="/gallery" element={<Gallery />} />
      </Routes>
    </BrowserRouter>
  )
}
```

- [ ] **Step 5: Create placeholder pages and verify dev server runs**

```tsx
// frontend/src/pages/Chat.tsx
export default function Chat() {
  return <div className="min-h-screen bg-gray-900 text-white p-4">Chat page placeholder</div>
}
```

```tsx
// frontend/src/pages/Gallery.tsx
export default function Gallery() {
  return <div className="min-h-screen bg-gray-900 text-white p-4">Gallery page placeholder</div>
}
```

Run: `cd frontend && npm run dev`
Expected: Dev server on http://localhost:5173, both routes render, Tailwind classes work.

---

### Task 12: Chat page — hooks and components

**Files:**
- Create: `frontend/src/hooks/useSession.ts`
- Create: `frontend/src/hooks/useGenerate.ts`
- Create: `frontend/src/components/Sidebar.tsx`
- Create: `frontend/src/components/ChatThread.tsx`
- Create: `frontend/src/components/PromptInput.tsx`
- Create: `frontend/src/components/VideoPlayer.tsx`
- Create: `frontend/src/components/ProgressBar.tsx`
- Create: `frontend/src/components/ErrorMessage.tsx`
- Modify: `frontend/src/pages/Chat.tsx`

- [ ] **Step 1: Implement useSession hook**

```typescript
// frontend/src/hooks/useSession.ts
import { useState, useEffect, useCallback } from 'react'
import api from '../api/client'
import type { SessionSummary, SessionDetail } from '../types'

export function useSessions() {
  const [sessions, setSessions] = useState<SessionSummary[]>([])

  const fetchSessions = useCallback(async () => {
    const resp = await api.get('/sessions')
    setSessions(resp.data)
  }, [])

  useEffect(() => { fetchSessions() }, [fetchSessions])

  const createSession = async (title?: string) => {
    const resp = await api.post('/sessions', { title })
    await fetchSessions()
    return resp.data.id as string
  }

  const deleteSession = async (id: string) => {
    await api.delete(`/sessions/${id}`)
    await fetchSessions()
  }

  return { sessions, createSession, deleteSession, refreshSessions: fetchSessions }
}

export function useSessionDetail(sessionId: string | null) {
  const [session, setSession] = useState<SessionDetail | null>(null)

  const fetchSession = useCallback(async () => {
    if (!sessionId) { setSession(null); return }
    const resp = await api.get(`/sessions/${sessionId}`)
    setSession(resp.data)
  }, [sessionId])

  useEffect(() => { fetchSession() }, [fetchSession])

  return { session, refreshSession: fetchSession }
}
```

- [ ] **Step 2: Implement useGenerate hook with SSE**

```typescript
// frontend/src/hooks/useGenerate.ts
import { useState, useCallback, useRef } from 'react'
import api from '../api/client'
import type { SSEEvent } from '../types'

export function useGenerate() {
  const [status, setStatus] = useState<SSEEvent | null>(null)
  const [isGenerating, setIsGenerating] = useState(false)
  const eventSourceRef = useRef<EventSource | null>(null)

  const generate = useCallback(async (
    sessionId: string,
    message: string,
    onComplete: () => void,
  ) => {
    setIsGenerating(true)
    setStatus(null)

    const resp = await api.post(`/sessions/${sessionId}/generate`, { message })
    const jobId = resp.data.job_id

    // Open SSE connection
    const es = new EventSource(`/api/events/${jobId}`)
    eventSourceRef.current = es

    es.onmessage = (event) => {
      const data: SSEEvent = JSON.parse(event.data)
      setStatus(data)
      if (['completed', 'failed', 'cancelled'].includes(data.status)) {
        es.close()
        setIsGenerating(false)
        onComplete()
      }
    }

    es.onerror = () => {
      es.close()
      setIsGenerating(false)
      setStatus({ status: 'failed', error: 'Connection lost' })
      onComplete()
    }

    return jobId
  }, [])

  const cancel = useCallback(async (jobId: string) => {
    eventSourceRef.current?.close()
    await api.post(`/jobs/${jobId}/cancel`)
    setIsGenerating(false)
    setStatus({ status: 'cancelled' })
  }, [])

  return { generate, cancel, status, isGenerating }
}
```

- [ ] **Step 3: Implement UI components**

```tsx
// frontend/src/components/Sidebar.tsx
import { Plus, Trash2, Image } from 'lucide-react'
import { Link } from 'react-router-dom'
import type { SessionSummary } from '../types'

interface Props {
  sessions: SessionSummary[]
  activeId: string | null
  onSelect: (id: string) => void
  onCreate: () => void
  onDelete: (id: string) => void
}

export default function Sidebar({ sessions, activeId, onSelect, onCreate, onDelete }: Props) {
  return (
    <div className="w-64 bg-gray-800 h-screen flex flex-col border-r border-gray-700">
      <div className="p-4 flex items-center justify-between border-b border-gray-700">
        <h1 className="text-lg font-bold font-mono">Manimator</h1>
        <Link to="/gallery" className="text-gray-400 hover:text-white" title="Gallery">
          <Image className="h-5 w-5" />
        </Link>
      </div>
      <button
        onClick={onCreate}
        className="m-3 p-2 border border-gray-600 rounded-md text-sm flex items-center gap-2 hover:bg-gray-700 transition-colors"
      >
        <Plus className="h-4 w-4" /> New Session
      </button>
      <div className="flex-1 overflow-y-auto">
        {sessions.map((s) => (
          <div
            key={s.id}
            onClick={() => onSelect(s.id)}
            className={`px-4 py-3 cursor-pointer flex items-center justify-between group hover:bg-gray-700 ${
              s.id === activeId ? 'bg-gray-700' : ''
            }`}
          >
            <span className="truncate text-sm">{s.title || 'Untitled'}</span>
            <button
              onClick={(e) => { e.stopPropagation(); onDelete(s.id) }}
              className="opacity-0 group-hover:opacity-100 text-gray-400 hover:text-red-400"
            >
              <Trash2 className="h-4 w-4" />
            </button>
          </div>
        ))}
      </div>
    </div>
  )
}
```

```tsx
// frontend/src/components/ProgressBar.tsx
import type { SSEEvent } from '../types'

const STEPS = ['generating', 'validating', 'rendering']

interface Props {
  status: SSEEvent | null
}

export default function ProgressBar({ status }: Props) {
  if (!status) return null

  // 'retrying' is a transient status — show as returning to 'generating'
  const displayStatus = status.status === 'retrying' ? 'generating' : status.status
  const attempt = status.attempt

  return (
    <div className="bg-gray-800 rounded-lg p-4 border border-gray-700">
      {attempt && attempt > 1 && (
        <div className="mb-2">
          <span className="text-xs text-yellow-400">(Attempt {attempt}/3)</span>
          {status.reason && (
            <span className="text-xs text-gray-500 ml-2">— {status.reason}</span>
          )}
        </div>
      )}
      <div className="flex gap-2">
        {STEPS.map((step) => {
          const isActive = step === displayStatus
          const isPast = STEPS.indexOf(step) < STEPS.indexOf(displayStatus)
          return (
            <div key={step} className="flex-1">
              <div
                className={`h-2 rounded-full transition-colors ${
                  isActive ? 'bg-blue-500 animate-pulse' : isPast ? 'bg-blue-500' : 'bg-gray-600'
                }`}
              />
              <span className={`text-xs mt-1 block capitalize ${isActive ? 'text-blue-400' : 'text-gray-500'}`}>
                {step}
              </span>
            </div>
          )
        })}
      </div>
    </div>
  )
}
```

```tsx
// frontend/src/components/VideoPlayer.tsx
import { Download } from 'lucide-react'

interface Props {
  videoUrl: string
}

export default function VideoPlayer({ videoUrl }: Props) {
  return (
    <div className="bg-gray-800 rounded-lg overflow-hidden border border-gray-700">
      <div className="p-3 flex justify-between items-center border-b border-gray-700">
        <span className="text-sm font-medium">Generated Animation</span>
        <a
          href={videoUrl}
          download
          className="p-1.5 bg-blue-600 hover:bg-blue-700 rounded-full transition-colors"
          title="Download"
        >
          <Download className="h-4 w-4" />
        </a>
      </div>
      <div className="p-3">
        <video controls className="w-full rounded" preload="metadata">
          <source src={videoUrl} type="video/mp4" />
        </video>
      </div>
    </div>
  )
}
```

```tsx
// frontend/src/components/ErrorMessage.tsx
interface Props {
  error: string
}

export default function ErrorMessage({ error }: Props) {
  return (
    <div className="bg-red-900/30 border border-red-800 rounded-lg p-4">
      <p className="text-red-300 text-sm">{error}</p>
      <p className="text-gray-400 text-xs mt-2">Try rephrasing your description or simplifying the animation.</p>
    </div>
  )
}
```

```tsx
// frontend/src/components/ChatThread.tsx
import type { Message, SSEEvent } from '../types'
import VideoPlayer from './VideoPlayer'
import ProgressBar from './ProgressBar'
import ErrorMessage from './ErrorMessage'

interface Props {
  messages: Message[]
  activeStatus: SSEEvent | null
  isGenerating: boolean
}

export default function ChatThread({ messages, activeStatus, isGenerating }: Props) {
  return (
    <div className="flex-1 overflow-y-auto p-6 space-y-4">
      {messages.map((msg) => (
        <div key={msg.id} className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}>
          <div className={`max-w-2xl rounded-lg p-4 ${
            msg.role === 'user' ? 'bg-blue-600' : 'bg-gray-800 border border-gray-700'
          }`}>
            <p className="text-sm">{msg.content}</p>
            {msg.role === 'assistant' && msg.job_id && (
              <div className="mt-3">
                {msg.content === 'Animation generated successfully.' ? (
                  <VideoPlayer videoUrl={`/api/videos/${msg.job_id}/file`} />
                ) : (
                  <ErrorMessage error={msg.content} />
                )}
              </div>
            )}
          </div>
        </div>
      ))}
      {isGenerating && (
        <div className="flex justify-start">
          <div className="max-w-2xl w-full">
            <ProgressBar status={activeStatus} />
          </div>
        </div>
      )}
    </div>
  )
}
```

```tsx
// frontend/src/components/PromptInput.tsx
import { Send, X } from 'lucide-react'
import { useState } from 'react'

interface Props {
  onSubmit: (message: string) => void
  onCancel?: () => void
  isGenerating: boolean
}

export default function PromptInput({ onSubmit, onCancel, isGenerating }: Props) {
  const [value, setValue] = useState('')

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault()
    if (value.trim() && !isGenerating) {
      onSubmit(value.trim())
      setValue('')
    }
  }

  return (
    <form onSubmit={handleSubmit} className="p-4 border-t border-gray-700">
      <div className="flex gap-2 max-w-3xl mx-auto">
        <textarea
          value={value}
          onChange={(e) => setValue(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); handleSubmit(e) }
          }}
          placeholder="Describe the animation you want..."
          className="flex-1 bg-gray-800 border border-gray-600 rounded-lg p-3 text-sm resize-none focus:outline-none focus:border-blue-500 transition-colors"
          rows={2}
          disabled={isGenerating}
        />
        {isGenerating ? (
          <button
            type="button"
            onClick={onCancel}
            className="px-4 bg-red-600 hover:bg-red-700 rounded-lg transition-colors"
          >
            <X className="h-5 w-5" />
          </button>
        ) : (
          <button
            type="submit"
            disabled={!value.trim()}
            className="px-4 bg-blue-600 hover:bg-blue-700 disabled:opacity-50 rounded-lg transition-colors"
          >
            <Send className="h-5 w-5" />
          </button>
        )}
      </div>
    </form>
  )
}
```

- [ ] **Step 4: Wire up Chat page**

```tsx
// frontend/src/pages/Chat.tsx
import { useState, useRef, useEffect } from 'react'
import { useSearchParams } from 'react-router-dom'
import Sidebar from '../components/Sidebar'
import ChatThread from '../components/ChatThread'
import PromptInput from '../components/PromptInput'
import { useSessions, useSessionDetail } from '../hooks/useSession'
import { useGenerate } from '../hooks/useGenerate'

export default function Chat() {
  const [searchParams] = useSearchParams()
  const [activeSessionId, setActiveSessionId] = useState<string | null>(
    searchParams.get('session')
  )

  // Handle navigation from Gallery with ?session= param
  useEffect(() => {
    const sessionFromUrl = searchParams.get('session')
    if (sessionFromUrl) setActiveSessionId(sessionFromUrl)
  }, [searchParams])
  const { sessions, createSession, deleteSession } = useSessions()
  const { session, refreshSession } = useSessionDetail(activeSessionId)
  const { generate, cancel, status, isGenerating } = useGenerate()
  const activeJobIdRef = useRef<string | null>(null)

  const handleNewSession = async () => {
    const id = await createSession()
    setActiveSessionId(id)
  }

  const handleSend = async (message: string) => {
    let sessionId = activeSessionId
    if (!sessionId) {
      sessionId = await createSession()
      setActiveSessionId(sessionId)
    }
    const jobId = await generate(sessionId, message, () => {
      refreshSession()
    })
    activeJobIdRef.current = jobId
  }

  const handleCancel = () => {
    if (activeJobIdRef.current) {
      cancel(activeJobIdRef.current)
    }
  }

  const handleDeleteSession = async (id: string) => {
    await deleteSession(id)
    if (activeSessionId === id) {
      setActiveSessionId(null)
    }
  }

  return (
    <div className="flex h-screen bg-gray-900 text-gray-100">
      <Sidebar
        sessions={sessions}
        activeId={activeSessionId}
        onSelect={setActiveSessionId}
        onCreate={handleNewSession}
        onDelete={handleDeleteSession}
      />
      <div className="flex-1 flex flex-col">
        {activeSessionId ? (
          <>
            <ChatThread
              messages={session?.messages || []}
              activeStatus={status}
              isGenerating={isGenerating}
            />
            <PromptInput
              onSubmit={handleSend}
              onCancel={handleCancel}
              isGenerating={isGenerating}
            />
          </>
        ) : (
          <div className="flex-1 flex flex-col items-center justify-center">
            <h1 className="text-4xl font-bold font-mono mb-2">Manimator</h1>
            <p className="text-lg text-gray-400 italic mb-8">Manimating your vision, frame by frame</p>
            <button
              onClick={handleNewSession}
              className="px-6 py-3 bg-blue-600 hover:bg-blue-700 rounded-lg text-sm transition-colors"
            >
              Start a new session
            </button>
          </div>
        )}
      </div>
    </div>
  )
}
```

- [ ] **Step 5: Verify Chat page renders and connects to backend**

Run both servers:
```bash
# Terminal 1
cd backend && python main.py

# Terminal 2
cd frontend && npm run dev
```

Open http://localhost:5173 — verify sidebar, new session, message sending works.

---

### Task 13: Gallery page

**Files:**
- Create: `frontend/src/hooks/useVideos.ts`
- Create: `frontend/src/components/VideoCard.tsx`
- Create: `frontend/src/components/TagFilter.tsx`
- Modify: `frontend/src/pages/Gallery.tsx`

- [ ] **Step 1: Implement useVideos hook**

```typescript
// frontend/src/hooks/useVideos.ts
import { useState, useEffect, useCallback } from 'react'
import api from '../api/client'
import type { JobOut } from '../types'

export function useVideos() {
  const [videos, setVideos] = useState<JobOut[]>([])
  const [total, setTotal] = useState(0)
  const [page, setPage] = useState(1)
  const [activeTags, setActiveTags] = useState<string[]>([])

  const fetchVideos = useCallback(async () => {
    const params = new URLSearchParams()
    params.set('page', String(page))
    params.set('limit', '12')
    activeTags.forEach((t) => params.append('tag', t))
    const resp = await api.get(`/videos?${params}`)
    setVideos(resp.data.videos)
    setTotal(resp.data.total)
  }, [page, activeTags])

  useEffect(() => { fetchVideos() }, [fetchVideos])

  return { videos, total, page, setPage, activeTags, setActiveTags, refreshVideos: fetchVideos }
}
```

- [ ] **Step 2: Implement VideoCard and TagFilter**

```tsx
// frontend/src/components/VideoCard.tsx
import { useNavigate } from 'react-router-dom'
import type { JobOut } from '../types'

interface Props {
  video: JobOut
}

export default function VideoCard({ video }: Props) {
  const navigate = useNavigate()

  return (
    <div
      onClick={() => navigate(`/?session=${video.session_id}`)}
      className="bg-gray-800 rounded-lg overflow-hidden border border-gray-700 cursor-pointer hover:border-gray-500 transition-colors"
    >
      <div className="aspect-video bg-gray-900">
        <video preload="metadata" className="w-full h-full object-cover">
          <source src={video.video_url || ''} type="video/mp4" />
        </video>
      </div>
      <div className="p-3">
        <p className="text-sm truncate">{video.prompt}</p>
        {video.tags.length > 0 && (
          <div className="flex gap-1 mt-2 flex-wrap">
            {video.tags.map((t) => (
              <span key={t} className="text-xs bg-gray-700 px-2 py-0.5 rounded-full">{t}</span>
            ))}
          </div>
        )}
      </div>
    </div>
  )
}
```

```tsx
// frontend/src/components/TagFilter.tsx
interface Props {
  tags: string[]
  activeTags: string[]
  onToggle: (tag: string) => void
}

export default function TagFilter({ tags, activeTags, onToggle }: Props) {
  if (tags.length === 0) return null

  return (
    <div className="flex gap-2 flex-wrap">
      {tags.map((tag) => (
        <button
          key={tag}
          onClick={() => onToggle(tag)}
          className={`text-sm px-3 py-1 rounded-full border transition-colors ${
            activeTags.includes(tag)
              ? 'bg-blue-600 border-blue-600'
              : 'border-gray-600 hover:border-gray-400'
          }`}
        >
          {tag}
        </button>
      ))}
    </div>
  )
}
```

- [ ] **Step 3: Wire up Gallery page**

```tsx
// frontend/src/pages/Gallery.tsx
import { Link } from 'react-router-dom'
import { ArrowLeft, ChevronLeft, ChevronRight } from 'lucide-react'
import { useVideos } from '../hooks/useVideos'
import VideoCard from '../components/VideoCard'
import TagFilter from '../components/TagFilter'

export default function Gallery() {
  const { videos, total, page, setPage, activeTags, setActiveTags } = useVideos()

  // Collect all unique tags from loaded videos
  const allTags = [...new Set(videos.flatMap((v) => v.tags))]
  const totalPages = Math.ceil(total / 12)

  const handleToggleTag = (tag: string) => {
    setActiveTags((prev) =>
      prev.includes(tag) ? prev.filter((t) => t !== tag) : [...prev, tag]
    )
    setPage(1)
  }

  return (
    <div className="min-h-screen bg-gray-900 text-gray-100 p-6">
      <div className="max-w-6xl mx-auto">
        <div className="flex items-center gap-4 mb-6">
          <Link to="/" className="text-gray-400 hover:text-white">
            <ArrowLeft className="h-5 w-5" />
          </Link>
          <h1 className="text-2xl font-bold font-mono">Gallery</h1>
        </div>

        <div className="mb-6">
          <TagFilter tags={allTags} activeTags={activeTags} onToggle={handleToggleTag} />
        </div>

        {videos.length === 0 ? (
          <p className="text-gray-400 text-center py-12">No videos yet. Start creating!</p>
        ) : (
          <>
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
              {videos.map((v) => (
                <VideoCard key={v.id} video={v} />
              ))}
            </div>

            {totalPages > 1 && (
              <div className="flex justify-center gap-4 mt-6">
                <button
                  onClick={() => setPage((p) => Math.max(1, p - 1))}
                  disabled={page === 1}
                  className="p-2 disabled:opacity-50"
                >
                  <ChevronLeft className="h-5 w-5" />
                </button>
                <span className="py-2 text-sm">{page} / {totalPages}</span>
                <button
                  onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                  disabled={page === totalPages}
                  className="p-2 disabled:opacity-50"
                >
                  <ChevronRight className="h-5 w-5" />
                </button>
              </div>
            )}
          </>
        )}
      </div>
    </div>
  )
}
```

- [ ] **Step 4: Verify Gallery renders with data from backend**

Run both servers, generate a video, then visit http://localhost:5173/gallery.

---

## Chunk 4: Integration and Cleanup

### Task 14: End-to-end smoke test

- [ ] **Step 1: Start both servers**

```bash
# Terminal 1
cd backend && python main.py

# Terminal 2
cd frontend && npm run dev
```

- [ ] **Step 2: Test the full flow**

1. Open http://localhost:5173
2. Click "Start a new session"
3. Type "Draw a blue circle that transforms into a red square"
4. Verify progress bar shows: Generating → Validating → Rendering
5. Verify video appears inline in the chat
6. Type "Now make it spin before transforming"
7. Verify second video builds on the first (iterative)
8. Open Gallery, verify both videos appear
9. Navigate back to the chat session from gallery

- [ ] **Step 3: Test error/cancel flows**

1. Type an intentionally vague prompt that may fail
2. Verify auto-retry works (progress bar resets with attempt count)
3. During a generation, click the cancel button
4. Verify the generation stops and "cancelled" status appears

---

### Task 15: Clean up old code

- [ ] **Step 1: Remove old Flask app**

Delete `app.py` from root (the old Flask single-file backend).

- [ ] **Step 2: Remove old frontend**

Delete the `manim-video-generator/` directory (old CRA app).

- [ ] **Step 3: Update root .gitignore**

Ensure `.gitignore` covers:
```
backend/.env
backend/storage/
media/
static/
codes/
__pycache__/
*.pyc
node_modules/
frontend/dist/
```

- [ ] **Step 4: Update CLAUDE.md**

Update `CLAUDE.md` to reflect the new project structure (FastAPI backend, Vite frontend, new commands).

- [ ] **Step 5: Update README.md**

Update `README.md` with new setup and run instructions.
