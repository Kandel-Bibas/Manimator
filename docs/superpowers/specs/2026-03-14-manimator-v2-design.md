# Manimator v2 — Design Spec

## Overview

Manimator is a local, single-user text-to-animation tool. Users describe animations in natural language, and the system generates Manim videos. This spec covers the migration from the current single-file Flask + OpenAI prototype to a modular FastAPI + Gemini 3.1 app with a conversational chat interface.

## Precondition

**Rotate the leaked OpenAI API key.** The current `app.py` has a plaintext API key committed to git history. This must be revoked immediately regardless of the v2 migration.

## Goals

1. **Migrate to Gemini 3.1** — replace legacy OpenAI SDK (v0.28.0) with `google-genai` SDK
2. **Conversational iteration** — chat-based UX where users iterate on animations ("make it red", "slow it down") within a session
3. **Persistent history** — all sessions, prompts, and videos stored in SQLite, survive restarts
4. **Live progress** — SSE-driven status updates during generation
5. **Video gallery** — browse past generations by session or individually, with tag filtering
6. **Better error UX** — auto-retry with structured error context, surface friendly messages when exhausted
7. **Safety** — import allowlist on generated code, no hardcoded API keys
8. **Modernize frontend** — CRA to Vite + React + TypeScript + Tailwind

---

## Backend Architecture

### Stack

- **Framework:** FastAPI
- **LLM:** Gemini 3.1 via `google-genai` SDK (no LangChain)
- **Database:** SQLite via async SQLAlchemy + aiosqlite
- **Config:** pydantic-settings loading from `.env`

### Package Structure

```
backend/
├── main.py              # FastAPI app, lifespan, CORS
├── config.py            # Settings (GEMINI_API_KEY, DB path, etc.)
├── .env                 # API key (gitignored)
├── routers/
│   ├── generate.py      # POST /api/sessions/{id}/generate + POST /api/jobs/{id}/cancel
│   ├── sessions.py      # Session CRUD endpoints
│   ├── videos.py        # Gallery endpoints
│   └── events.py        # SSE progress stream
├── services/
│   ├── gemini.py        # Gemini interaction, prompt templates, context windowing
│   ├── validator.py     # AST parse + import allowlist safety check
│   ├── renderer.py      # Async Manim subprocess, output handling, cleanup
│   └── jobs.py          # Job lifecycle: create, update status, retry orchestration
├── models/
│   ├── database.py      # SQLAlchemy engine, session factory, table definitions
│   └── schemas.py       # Pydantic request/response models
├── storage/
│   ├── codes/           # Generated .py files
│   ├── videos/          # Final .mp4 files
│   └── manimator.db     # SQLite database
└── requirements.txt
```

---

## Video Generation Pipeline

### Current Problems

| Issue | Current behavior | Risk |
|---|---|---|
| Security | Generated code runs unsandboxed | Arbitrary code execution |
| Validation | `ast.parse` only (syntax check) | Dangerous imports pass through |
| Prompt quality | Single generic prompt, no examples | Inconsistent Manim output |
| Error retry | Dumps entire code + error into flat string | LLM confused on retry 2+ |
| Video discovery | Walks `media/` for any `.mp4` | Could pick up wrong file |
| No cleanup | Files accumulate in `codes/` and `media/` | Disk fills up |

### New Pipeline

```
User message
    │
    ▼
1. CONTEXT ASSEMBLY
   System prompt + last working code + last 2-3 messages + new message
   (constant token cost regardless of session length)
    │
    ▼
2. GEMINI GENERATION
   google-genai SDK, Gemini 3.1, temperature 0
    │
    ▼
3. CODE EXTRACTION
   Parse markdown fences from response
    │
    ▼
4. SAFETY VALIDATION
   ast.parse (syntax) + AST walk for import allowlist.
   Allowed: manim, numpy, math, colour.
   Reject everything else before execution.
    │
    ▼
5. RENDER
   asyncio.create_subprocess_exec — non-blocking, no timeout.
   Output path is deterministic: storage/videos/{job_id}.mp4
   Capture stdout/stderr for progress and error reporting.
   User can cancel from frontend (kills subprocess).
    │
    ▼
6. SUCCESS → store video, save metadata + code to SQLite, delete media/ artifacts
   FAILURE → structured retry (error type + stderr + original intent), max 3 attempts
```

### Import Allowlist

The validator AST-walks the generated code and checks every `import` and `from ... import` statement against an allowlist:

```python
ALLOWED_MODULES = {"manim", "numpy", "math", "colour"}
```

The validator checks the **module source name** (i.e., `node.module` for `from X import ...` and `alias.name` for `import X`), not aliases. `import numpy as np` is allowed because the module name is `numpy`. Any import outside this set → code is rejected and retried with a note to Gemini that the import is not allowed.

### Structured Retry

On failure, instead of stuffing the full code + error into a nested prompt, send Gemini:
- Error type: `syntax_error | import_violation | render_error`
- Specific error message (relevant stderr lines only)
- The original user intent (from the session, not re-nested)
- Instruction to fix the specific issue

Max 3 attempts. On exhaustion, surface a user-friendly error in the chat.

### Context Windowing (Token Efficiency)

Each Gemini call includes:
1. **System prompt** — Manim expert role, version constraints, few-shot examples (~500 tokens, fixed)
2. **Last working Manim code** — the accumulated state of the animation (~200-500 tokens)
3. **Last 2-3 user messages** — recent conversational context
4. **Current user message**

Full conversation history is stored in SQLite for the chat UI but NOT sent to the model. The last working code captures the cumulative effect of all prior turns.

---

## Data Model

### Tables

```sql
sessions:
  id          TEXT PRIMARY KEY      -- UUID
  title       TEXT                  -- auto-generated from first prompt, editable
  created_at  TIMESTAMP
  updated_at  TIMESTAMP

messages:
  id          TEXT PRIMARY KEY      -- UUID
  session_id  TEXT REFERENCES sessions(id)
  role        TEXT NOT NULL         -- 'user' | 'assistant'
  content     TEXT NOT NULL         -- user's message or status text
  job_id      TEXT REFERENCES jobs(id)  -- links assistant message to its job (nullable for user messages)
  created_at  TIMESTAMP

jobs:
  id            TEXT PRIMARY KEY    -- UUID
  session_id    TEXT REFERENCES sessions(id)
  prompt        TEXT NOT NULL       -- the user message that triggered this job
  status        TEXT NOT NULL       -- pending | generating | validating | rendering | completed | failed | cancelled
  video_path    TEXT                -- relative path: videos/{job_id}.mp4
  code          TEXT                -- the generated Manim code
  error_message TEXT                -- last error if failed (user-friendly)
  attempts      INTEGER DEFAULT 0
  created_at    TIMESTAMP
  completed_at  TIMESTAMP

tags:
  id      INTEGER PRIMARY KEY
  job_id  TEXT REFERENCES jobs(id)
  name    TEXT NOT NULL
```

### Indexes

- `messages.session_id` — loading a session's chat thread
- `jobs.session_id` — loading a session's jobs
- `tags.job_id` — gallery filtering by tag

### Key Relationships

- A **session** has many **messages** (the chat thread)
- A **message** with role `assistant` links to a **job** (the generation that produced it)
- A **job** has many **tags** (user-assigned, for gallery filtering)
- Videos are files at `storage/videos/{job_id}.mp4`; the DB stores the relative path

---

## API Endpoints

```
POST   /api/sessions                  Create new session, returns { session_id }
GET    /api/sessions                  List sessions (for sidebar), newest first
GET    /api/sessions/{id}             Get session with all messages
PATCH  /api/sessions/{id}             Update session (e.g., title)
  Body: { "title": "..." }
DELETE /api/sessions/{id}             Delete session + its jobs + video files

POST   /api/sessions/{id}/generate    Send message & generate video
  Body: { "message": "..." }
  Returns: { "job_id": "uuid" }
  → Creates user message, creates job, kicks off pipeline as background task

GET    /api/events/{job_id}           SSE progress stream for a job
  Emits: { status, attempt?, video_url?, error? }
  → Closes on terminal state (completed | failed | cancelled)

POST   /api/jobs/{job_id}/cancel      Cancel a running job (kills subprocess)
  Returns: { "status": "cancelled" }

GET    /api/videos                    Gallery listing
  Query: ?page=1&limit=20&tag=physics&tag=calculus
  Returns: { "videos": [...], "total": n }
  → Multiple tag params supported, OR logic (matches any tag). Omit tag param for all videos.

GET    /api/videos/{job_id}           Single video detail
  Returns: { id, prompt, status, video_url, code, tags, created_at, session_id }

GET    /api/videos/{job_id}/file      Serve video file (video/mp4)

POST   /api/videos/{job_id}/tags      Add/replace tags
  Body: { "tags": ["physics", "calculus"] }

DELETE /api/videos/{job_id}           Delete video file + DB record
```

### Background Task Flow

1. `POST /api/sessions/{id}/generate` creates the job and returns `job_id` immediately
2. Background task runs the pipeline, updating `jobs.status` as it progresses
3. Client opens `GET /api/events/{job_id}` to watch via SSE
4. Pipeline pushes status changes to an `asyncio.Queue` per job; SSE endpoint awaits the queue and emits immediately (no polling, no missed intermediate states)
5. Stream closes on terminal state (`completed`, `failed`, or `cancelled`)

If client disconnects, the backend finishes the job — the result appears in the session when they return.

### Cancel

`POST /api/jobs/{job_id}/cancel` kills the Manim subprocess and sets job status to `cancelled`. The SSE stream emits a final `{ status: "cancelled" }` event and closes.

---

## Frontend Architecture

### Stack

Vite + React + TypeScript + Tailwind CSS

### Structure

```
frontend/
├── index.html
├── vite.config.ts
├── tailwind.config.js
├── tsconfig.json
├── package.json
└── src/
    ├── main.tsx
    ├── App.tsx                 # Router: / (chat) and /gallery
    ├── api/
    │   └── client.ts           # Axios for REST calls, browser-native EventSource for SSE
    ├── hooks/
    │   ├── useGenerate.ts      # POST generate + SSE subscription
    │   ├── useSession.ts       # Session CRUD + message loading
    │   └── useVideos.ts        # Gallery fetching + pagination
    ├── pages/
    │   ├── Chat.tsx            # Main chat interface
    │   └── Gallery.tsx         # Video library with tag filtering
    ├── components/
    │   ├── Sidebar.tsx         # Session list (left panel)
    │   ├── ChatThread.tsx      # Message bubbles + inline videos
    │   ├── PromptInput.tsx     # Text input at bottom of chat
    │   ├── VideoPlayer.tsx     # Inline video with download button
    │   ├── ProgressBar.tsx     # SSE-driven step indicator
    │   ├── VideoCard.tsx       # Thumbnail + prompt preview for gallery
    │   ├── TagFilter.tsx       # Tag pills for gallery filtering
    │   └── ErrorMessage.tsx    # Friendly error in chat with retry suggestion
    └── types/
        └── index.ts
```

### Pages

**Chat (/)** — the main interface:
- Left sidebar: list of sessions (like ChatGPT), "New Session" button
- Center: chat thread with user messages and assistant responses (video + status)
- Bottom: prompt input
- Each assistant message shows: progress bar (while generating) → video player (on success) → error message (on failure)

**Gallery (/gallery):**
- Grid of video cards showing thumbnail (browser-native `<video preload="metadata">` poster frame — no ffmpeg dependency), prompt preview, and tags
- Filter by tag, paginated
- Click card → opens session that created it, scrolled to that message

### SSE Integration

`useGenerate` hook:
1. POSTs to `/api/sessions/{id}/generate`
2. Opens `EventSource` to `/api/events/{job_id}`
3. Updates local state on each event → drives `ProgressBar`
4. On `completed`, adds the video to the chat thread
5. On `failed`, shows `ErrorMessage` in the chat

---

## Error UX

### Auto-Retry (Invisible to User)

When the pipeline fails, the backend retries with structured error context (up to 3 attempts). The user sees the progress bar show "(Attempt 2/3)" but doesn't need to act.

SSE emits a transient event: `{ status: "retrying", attempt: 2, reason: "Render failed: missing import" }`. Note: `retrying` is a transient SSE-only status, not persisted to `jobs.status` in the DB. The DB status remains at the last pipeline stage (e.g., `rendering`) during retries.

### User-Facing Errors (All Retries Exhausted)

Error appears as a chat message with:
- What went wrong in plain language
- Suggestion for how to adjust the prompt
- User can just type a follow-up message naturally: "try using Axes instead"

### Error Category Mapping

| Internal error | User sees |
|---|---|
| Import allowlist rejection | Never surfaces — auto-retried silently |
| Manim `NameError` / `AttributeError` | "The animation used a Manim feature incorrectly — try simplifying your description" |
| Gemini API error | "AI service temporarily unavailable — try again in a moment" |
| User cancelled | "Generation cancelled" (job status: `cancelled`) |

---

## Configuration

All config via `pydantic-settings` loading from `backend/.env`:

```env
GEMINI_API_KEY=your-key-here
DATABASE_URL=sqlite+aiosqlite:///storage/manimator.db
MANIM_QUALITY=m          # -qm (720p30)
MAX_RETRY_ATTEMPTS=3
CORS_ORIGINS=http://localhost:5173
```

`.env` is gitignored. A `.env.example` is committed with placeholder values.

---

## What's NOT in Scope

- Authentication / multi-user — this is a local single-user tool
- Cloud deployment — runs on your machine
- Auto-tagging via LLM — can be added later, not v1
- Code preview/edit before render — future feature, data model supports it (code stored in DB)
- WebSockets — SSE is sufficient for unidirectional progress updates
- LangChain — direct google-genai SDK is all that's needed
