# Meeting Prep Agent

Intelligent meeting preparation agent that learns from past interactions and follows up on commitments.

## Architecture

- **Frontend**: Next.js (React) - web interface
- **Backend**: FastAPI (Python) - REST API
- **Database**: PostgreSQL with pgvector extension

## Phases

| Phase | Goal | Branch |
|-------|------|--------|
| Phase 1 | Foundation MVP | `phase1-foundation` |
| Phase 2 | Persistent memory & retrieval | `phase2-memory` |
| Phase 3 | Commitment Intelligence | `feature/commitment-prep-automation` (current) |
| Phase 4 | Automatic Meeting Preparation | `feature/commitment-prep-automation` |

Use `feature/commitment-prep-automation` branch for Phases 3-4 work. Merge Phases 1-2 branches when ready.

## Setup

1. Copy `.env.example` to `.env` and fill in credentials
2. Install dependencies: `pip install -r requirements.txt`
3. Run migrations: `python -m backend.db.migrations`
4. Start services: `docker-compose up` or run components individually

## Development

```bash
# Start backend
uvicorn backend.main:app --reload --port 8000

# Start frontend  
npm run dev --prefix frontend
```

---

# MeetMind (Phases 1-2 Implementation)

This appendix documents the **MeetMind** AI-powered Personal Meeting Intelligence Agent built as Phases 1-2 of this repository.

## Overview

MeetMind remembers every important interaction a user has with another person — who they met, what was discussed, what decisions were made, what information was shared, and what topics were left unresolved. Users can ask questions like "What have I discussed with Rahul so far?" and get grounded, evidence-backed answers across all historical meetings.

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Frontend | Next.js 14, TypeScript, Tailwind CSS, Lucide React |
| Backend | FastAPI, SQLAlchemy (async), Pydantic v2 |
| Database | PostgreSQL + pgvector (Supabase) |
| AI | Google Gemini (gemini-1.5-flash, embedding-001) |
| Auth | Supabase Auth |
| Testing | pytest, httpx |

## Project Structure (MeetMind)

```
frontend/                 # Next.js frontend
  src/app/                # App Router pages
    dashboard/            # Dashboard overview
    contacts/             # Contact management (CRUD, timeline, memory)
    meetings/             # Meeting management, transcript upload
    memory/               # Semantic memory search
    assistant/            # AI Memory Assistant chat
  src/components/         # Shared UI components
  src/lib/                # API client, Supabase client
backend/app/              # FastAPI backend
  api/                    # REST endpoints (auth, contacts, meetings, memory, assistant, dashboard)
  core/                   # Config, auth
  db/                     # Database session, Alembic migrations
  models/                 # SQLAlchemy models
  schemas/                # Pydantic request/response schemas
  services/               # Business logic (transcript processing, Gemini, memory, retrieval, assistant)
  tests/                  # Backend tests
alembic.ini               # Alembic config
requirements.txt          # Python dependencies
```

## Database Tables

`users`, `contacts`, `meetings`, `meeting_participants`, `transcripts`, `meeting_summaries`, `memory_chunks`, `memory_embeddings`, `conversation_sessions`, `conversation_messages`

## Setup (MeetMind)

### Backend

1. `cp backend/.env.example backend/.env` and fill in credentials
2. `cd backend && pip install -r requirements.txt`
3. `alembic upgrade head` (run from `backend/`)
4. `uvicorn app.main:app --reload --port 8000`

### Frontend

1. `cp frontend/.env.example frontend/.env` and fill in credentials
2. `cd frontend && npm install`
3. `npm run dev` (runs at `http://localhost:3000`)

## API Documentation

Swagger UI: `http://localhost:8000/docs`

Key endpoints:

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/auth/register` | Register user |
| POST | `/api/auth/login` | Login |
| GET | `/api/contacts` | List contacts |
| POST | `/api/contacts` | Create contact |
| GET | `/api/contacts/{id}` | Get contact |
| PUT | `/api/contacts/{id}` | Update contact |
| DELETE | `/api/contacts/{id}` | Delete contact |
| GET | `/api/contacts/{id}/timeline` | Contact meeting timeline |
| GET | `/api/contacts/{id}/memory` | Contact memory chunks |
| GET | `/api/meetings` | List meetings |
| POST | `/api/meetings` | Create meeting |
| GET | `/api/meetings/{id}` | Get meeting |
| POST | `/api/meetings/{id}/upload` | Upload transcript |
| POST | `/api/meetings/{id}/summarize` | Generate AI summary |
| GET | `/api/meetings/{id}/summary` | Get summary |
| POST | `/api/memory/search` | Semantic memory search |
| POST | `/api/assistant/chat` | AI assistant chat |

## Core Features

### Phase 1 — Foundation & MVP

1. **Authentication**: Registration, login, logout, protected routes, user data isolation
2. **Dashboard**: Contact/meeting counts, recent meetings, empty states
3. **Contact CRUD**: Add, edit, delete, search; duplicate detection by email
4. **Meeting Management**: Create meetings, associate contacts, view details
5. **Transcript Upload**: TXT/PDF/DOCX upload with validation, text extraction
6. **AI Summarization**: Gemini-powered structured summaries (overview, topics, decisions, unresolved questions, key takeaways)

### Phase 2 — Persistent Relationship Memory

1. **Memory Pipeline**: Transcript → Summarization → Chunking → Embeddings → pgvector → Semantic Retrieval → AI Response
2. **Memory Chunking**: Configurable chunk size/overlap, sentence-boundary aware, source metadata retained
3. **Embedding Generation**: Gemini embeddings in pgvector with validation
4. **Semantic Search**: By contact, meeting, date range, topic; user-level isolation
5. **Contact-Specific Memory**: Chronological interaction timeline per contact
6. **AI Memory Assistant**: Conversational interface with source references to original meetings
7. **Source References**: Every factual answer cites meeting, date, and transcript excerpt

## Testing

```bash
cd backend
pip install pytest pytest-asyncio httpx
pytest app/tests/ -v
```

## Environment Variables

### Backend (`.env`)
```
SUPABASE_URL=
SUPABASE_SERVICE_ROLE_KEY=
SUPABASE_ANON_KEY=
DATABASE_URL=postgresql+asyncpg://user:pass@localhost:5432/meetmind
GEMINI_API_KEY=
GEMINI_MODEL=gemini-1.5-flash
GEMINI_EMBEDDING_MODEL=models/embedding-001
SECRET_KEY=
ENVIRONMENT=development
```

### Frontend (`.env`)
```
NEXT_PUBLIC_SUPABASE_URL=
NEXT_PUBLIC_SUPABASE_ANON_KEY=
NEXT_PUBLIC_API_URL=http://localhost:8000
```