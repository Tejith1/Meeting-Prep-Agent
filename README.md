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

---

# MeetMind Phases 5-6: Post-Meeting Intelligence & Advanced AI Innovations

## Overview

Phases 5-6 extend MeetMind with proactive post-meeting intelligence and advanced AI capabilities:

- **Phase 5**: Post-Meeting Intelligence - automated processing pipeline, commitment comparison, follow-up generation
- **Phase 6**: Advanced AI Innovations - gap detection, personalization, smart agendas, relationship intelligence, change detection, weekly reports

## New Database Tables

| Table | Purpose |
|-------|---------|
| `meeting_processing_jobs` | Track post-meeting processing pipeline status |
| `decisions` | Extracted decisions from meetings |
| `action_items` | Action items with owners, deadlines, priorities |
| `commitments` | Commitments with full history tracking |
| `commitment_events` | Audit trail of commitment changes |
| `followup_drafts` | AI-generated follow-up emails awaiting approval |
| `user_meeting_preferences` | Learned/configured user preferences |
| `meeting_agendas` | Generated meeting agendas |
| `meeting_agenda_items` | Individual agenda items |
| `weekly_reports` | Weekly intelligence summaries |
| `contact_insights` | AI-generated relationship insights |

## New API Endpoints

### Phase 5 - Post-Meeting Processing
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/meetings/{id}/process` | Start post-meeting processing pipeline |
| GET | `/api/meetings/{id}/processing-status` | Get processing status |
| GET | `/api/meetings/{id}/decisions` | Get meeting decisions |
| POST | `/api/decisions/{id}/review` | Approve/edit/reject decisions |
| GET | `/api/action-items/meeting/{id}` | Get meeting action items |
| POST | `/api/action-items` | Create action item |
| PUT | `/api/action-items/{id}` | Update action item |
| GET | `/api/commitments` | List commitments |
| GET | `/api/commitments/{id}/history` | Get commitment change history |
| GET | `/api/commitments/changes` | Get all commitment changes |
| GET | `/api/followups` | List follow-up drafts |
| POST | `/api/followups/generate` | Generate follow-up draft |
| PUT | `/api/followups/{id}` | Update follow-up draft |
| POST | `/api/followups/{id}/approve` | Approve follow-up draft |

### Phase 6 - Advanced AI Innovations
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/contacts/{id}/gaps` | Detect meeting gaps |
| GET | `/api/preferences` | List user preferences |
| POST | `/api/preferences` | Create/update preference |
| GET | `/api/preferences/suggestions` | Get AI-suggested preferences |
| POST | `/api/meetings/{id}/generate-agenda` | Generate smart agenda |
| GET | `/api/meetings/{id}/agenda` | Get meeting agenda |
| PUT | `/api/agenda-items/{id}` | Update agenda item |
| GET | `/api/contacts/{id}/insights` | Get relationship insights |
| GET | `/api/contacts/{id}/unresolved-topics` | Get unresolved topics |
| GET | `/api/commitments/changes` | Get all commitment changes |
| GET | `/api/commitments/{id}/timeline` | Get commitment timeline |
| GET | `/api/reports/weekly` | List weekly reports |
| POST | `/api/reports/weekly/generate` | Generate weekly report |
| POST | `/api/reports/weekly/auto-generate` | Auto-generate this week's report |

## New Frontend Pages

| Page | Path | Description |
|------|------|-------------|
| Post-Meeting Processing | `/meetings/[id]/processing` | Run and monitor processing pipeline |
| Post-Meeting Review | `/meetings/[id]/review` | Approve decisions, commitments, action items |
| Meeting Gaps | `/contacts/[id]/gaps` | View unresolved topics and pending commitments |
| Preferences | `/preferences` | Configure meeting style preferences |
| Smart Agenda | `/meetings/[id]/agenda` | Generate and edit meeting agendas |
| Relationship Insights | `/contacts/[id]/insights` | View relationship analytics dashboard |
| Weekly Reports | `/reports/weekly` | View and generate weekly intelligence reports |
| Commitment Changes | `/commitments/changes` | View all commitment modifications |

## Core Features

### Phase 5 — Post-Meeting Intelligence

1. **Post-Meeting Processing Pipeline**
   - Automated transcript analysis → decision extraction → commitment tracking → follow-up generation
   - Idempotent processing with status tracking
   - Human-in-the-loop review for all extracted information

2. **Structured Extraction**
   - Decisions with confidence scores and source references
   - Action items with owners, deadlines, priorities
   - Commitments with owners, deadlines, types

3. **Commitment Comparison Engine**
   - Detects new, updated, completed, superseded, and contradictory commitments
   - Preserves complete change history with `commitment_events`
   - Never deletes previous evidence

4. **Automatic Follow-up Generation**
   - AI-drafted emails with context from meeting
   - Requires explicit user approval before sending
   - Tracks draft status (draft → approved → sent)

5. **Post-Meeting Review Interface**
   - Unified view of all extracted information
   - Per-item approve/edit/reject workflow
   - Only verified information becomes confirmed memory

### Phase 6 — Advanced AI Innovations

1. **Meeting Gap Detector**
   - Identifies unresolved topics from previous meetings
   - Flags pending commitments with past deadlines
   - Compares against upcoming meeting agenda
   - Provides evidence-linked suggested actions

2. **Personal Meeting Style Learning**
   - Configurable preferences (length, format, tone, agenda style)
   - AI-suggested preferences from meeting history
   - User-verified learned preferences
   - Applied to briefings and agendas

3. **Smart Agenda Generator**
   - Retrieves historical context, pending commitments, unresolved topics
   - Uses user preferences for format and focus
   - Gap alerts as high-priority agenda items
   - User-editable with source references

4. **Relationship Intelligence Dashboard**
   - Meeting counts, frequency, commitment metrics
   - Repeated topics, unresolved topics, completion rates
   - AI-generated actionable insights
   - Visual timelines and trends

5. **Commitment Change Detection**
   - Tracks deadline changes, owner changes, requirement modifications
   - Detects repeatedly postponed commitments (3+ changes)
   - Identifies conflicting statements via AI
   - Complete timeline with evidence

6. **Weekly Intelligence Reports**
   - Automated weekly summaries
   - Metrics: meetings, commitments, action items
   - Important decisions, unresolved topics, priorities
   - Configurable schedule, in-app notifications

## Testing

```bash
cd backend
pip install pytest pytest-asyncio httpx
pytest app/tests/test_phase5_phase6.py -v
```

Tests cover:
- Post-meeting processing pipeline
- Decision and action item extraction
- Commitment comparison and history
- Follow-up draft generation
- Personalization preferences
- Agenda generation
- Gap detection
- Relationship intelligence
- Change detection
- Weekly reports
- End-to-end workflow

## Running the Application

### Backend
```bash
cd backend
cp .env.example .env  # Fill in credentials
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

### Frontend
```bash
cd frontend
cp .env.example .env  # Fill in credentials
npm install
npm run dev
```

The application will be available at:
- Frontend: http://localhost:3000
- Backend API: http://localhost:8000
- API Docs: http://localhost:8000/docs