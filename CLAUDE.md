# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Commands

### Backend (FastAPI)
```bash
cd backend
source .venv/bin/activate        # Python 3.12 venv
pip install -r requirements.txt
python main.py                   # Runs on port 8000 with auto-reload
```

### Backend Tests
```bash
cd backend
.venv/bin/python -m pytest tests/ -v     # All 35 tests
.venv/bin/python -m pytest tests/test_validator.py -v  # Single file
```

### Frontend (Vite + React + TypeScript + Tailwind)
```bash
cd frontend
npm install
npm run dev                      # Dev server on port 5173 (proxies /api to :8000)
npm run build                    # Production build
```

Both servers must run simultaneously. The Vite dev server proxies `/api/*` to `http://localhost:8000`.

## Architecture

Text-to-animation app with a conversational chat interface. Users describe animations, iterate on them in a chat session, and the system generates Manim videos.

**Backend** (`backend/` — modular FastAPI app):
- `main.py` — FastAPI app, CORS, lifespan (DB init), router registration
- `config.py` — pydantic-settings loading from `.env` (Gemini key, DB URL, etc.)
- `routers/` — API endpoints:
  - `sessions.py` — CRUD for chat sessions (`/api/sessions`)
  - `generate.py` — video generation (`/api/sessions/{id}/generate`) + cancel (`/api/jobs/{id}/cancel`)
  - `events.py` — SSE progress stream (`/api/events/{job_id}`)
  - `videos.py` — gallery listing, detail, file serving, tags (`/api/videos`)
- `services/` — business logic:
  - `gemini.py` — Gemini 3.1 via `google-genai` SDK, prompt templates, context windowing
  - `validator.py` — AST-based import allowlist (manim, numpy, math, colour only)
  - `renderer.py` — async Manim subprocess with cancellation support
  - `pipeline.py` — orchestrates generate → validate → render with structured retries (up to 3)
  - `jobs.py` — per-job asyncio.Queue for SSE + subprocess tracking
- `models/database.py` — async SQLAlchemy + aiosqlite (Session, Message, Job, Tag)
- `models/schemas.py` — Pydantic request/response models

**Frontend** (`frontend/` — Vite + React 18 + TypeScript + Tailwind):
- Two pages: Chat (`/`) and Gallery (`/gallery`)
- Chat uses SSE (EventSource) for real-time progress during generation
- Sessions persist in SQLite — survive restarts
- Context windowing: only last working code + recent messages sent to Gemini (constant token cost)

**Key flow:** User message → Gemini generates Manim code → import allowlist validation → async Manim render → video served via `/api/videos/{id}/file`. On failure, structured retry with error context.

## Key Constraints

- Gemini prompt targets **Manim Community v0.18.1** (`axes.plot()` not `get_graph()`)
- Import allowlist: only `manim`, `numpy`, `math`, `colour` — everything else rejected before execution
- Config via `.env` (gitignored) — never hardcode API keys
- Tests use in-memory SQLite via conftest.py monkeypatching — never touch production DB
