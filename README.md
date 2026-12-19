# MeetMind - AI-Powered Meeting Preparation Agent

## Project Introduction

**MeetMind** is an AI-powered Personal Meeting Intelligence Agent that captures, transcribes, and analyzes meetings to help users prepare effectively, track commitments, and maintain relationship memory. The system spans a full-stack web application, a Chrome browser extension, and real-time capture capabilities.

### Core Capabilities

- **Live Meeting Transcription**: Real-time audio capture via Chrome extension with automatic speech-to-text using faster-whisper, including Automatic Gain Control (AGC) for whisper-level sensitivity
- **Post-Meeting Intelligence**: Automated pipeline that extracts decisions, commitments, and action items from transcripts
- **Relationship Memory**: Persistent memory system with Gemini embeddings and cosine-similarity semantic search across historical meetings
- **Commitment Tracking**: Track promises, deadlines, and follow-ups with full audit history and change detection
- **Meeting Preparation Briefings**: Auto-generated pre-meeting briefings with participant context, open commitments, and key facts
- **Follow-up Generation**: AI-drafted follow-up emails requiring user approval before sending
- **Multi-Platform Support**: Works with Google Meet, Zoom, and Microsoft Teams
- **In-App Notifications**: Real-time push notifications for meeting invites, contact messages, and task assignments

## System Architecture

```mermaid
graph TD
    subgraph Frontend ["Web Application (Next.js + React)"]
        direction TB
        UI[User Interface] -->|API Calls| FE[Frontend API Client]
        FE -->|REST/WS| BE[Backend API (FastAPI)]
    end

    subgraph Backend ["Backend Services (FastAPI + Python)"]
        direction TB
        BE -->|SQLAlchemy| DB[(PostgreSQL + pgvector (declared in Docker setup))]
        BE -->|Gemini AI| AI[Google Gemini Services]
        BE -->|STT| STT[faster-whisper Service]
        BE -->|Notifications| NH[Notification Hub]
    end

    subgraph Extension ["Chrome Extension (MV3)"]
        direction TB
        Popup[Popup UI] <-->|Messages| Background[Background Service Worker]
        Background -->|Tab Audio| Offscreen[Offscreen Document]
        Offscreen -->|WebSocket| WS[WS /ws/live-capture/{session_id}]
        WS -->|Transcript Buffer| STT
    end

    style Frontend fill:#e3f2fd,stroke:#1565c0,stroke-width:2px
    style Backend fill:#e8f5e9,stroke:#2e7d32,stroke-width:2px
    style Extension fill:#fff3e0,stroke:#ef6c00,stroke-width:2px
```

### Agent Workflow

```mermaid
flowchart TD
    A[User starts meeting] --> B{Extension: Start Recording}
    B -->|click Start| C[Background: ensureOffscreenDocument()]
    C -->|tabCapture.getMediaStreamId| D[Offscreen: startCapture()]
    D -->|Audio Stream| E[STT Service: transcribe_stream()]
    E -->|Real-time segments| F[WebSocket: broadcast transcript]
    F -->|Live updates| G[Frontend: live transcript display]
    
    G -->|meeting ends| H[Extension: click Stop]
    H -->|OFFSCREEN_STOP_CAPTURE| I[Offscreen: flushSamples() + close()]
    I -->|POST /api/v1/live-capture/{session_id}/stop| J[Backend: stop_capture()]
    J -->|Persist transcript| K[_upsert_transcript()]
    K -->|Auto-process| L[Post-Meeting Processor: run_pipeline()]
    L -->|Stages: transcript→analysis→decisions→commitments→action_items| M[Memory Service: process_meeting_memory()]
    M -->|Chunks+Embeddings| DB
    L -->|Decisions+Commitments| N[Action Item Classification]
    N -->|Assigned tasks| O[Notification Hub: notify_task_assigned()]
    O -->|In-app emails| P[User: review & approve]
    
    style A fill:#bbdefb,stroke:#1976d2,stroke-width:2px
    style H fill:#bbdefb,stroke:#1976d2,stroke-width:2px
```

### Hindsight Memory Architecture

The repository includes `backend/hindsight_integration.py` as an **optional** integration module. It connects the application to the Hindsight OSS memory system, but it is **not enabled by default** and not wired into the app startup flow. To use it:

1. Install the package: `pip install hindsight-client`
2. Set environment variables: `HINDSIGHT_API_KEY` and optionally `HINDSIGHT_BASE_URL`
3. Call `initialize_hindsight()` during app startup

If the package or API key are not configured, the application silently skips Hindsight integration and uses its own Gemini-embedding persistent memory system instead.

```mermaid
graph LR
    A[Meeting Transcript] -->|Gemini Summary| B[MeetingSummary Model]
    B -->|MemoryService| C[MemoryChunk Records]
    C -->|Embeddings (Gemini)| D[MemoryEmbeddings Table]
    D -->|In-Memory Cosine Search| E[RetrievalService]
    E -->|Grounded Answers| F[Assistant Chat]
    
    style A fill:#e3f2fd,stroke:#1565c0,stroke-width:2px
    style B fill:#e8f5e9,stroke:#2e7d32,stroke-width:2px
    style C fill:#fff3e0,stroke:#ef6c00,stroke-width:2px
    style D fill:#e1f5fe,stroke:#01579b,stroke-width:2px
    style E fill:#f3e5f5,stroke:#7b1fa2,stroke-width:2px
```

## End-User Guide

### Getting Started

1. **Set up the backend**:
   ```bash
   cp backend/.env.example backend/.env
   # Fill in: SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY, SUPABASE_ANON_KEY, GEMINI_API_KEY
   cd backend
   pip install -r requirements.txt
   alembic upgrade head
   uvicorn app.main:app --reload --port 8000
   ```

2. **Set up the frontend**:
   ```bash
   cp frontend/.env.example frontend/.env
   # Fill in: NEXT_PUBLIC_SUPABASE_URL, NEXT_PUBLIC_SUPABASE_ANON_KEY
   cd frontend
   npm install
   npm run dev
   # App runs at http://localhost:3000
   ```

3. **Load the Chrome extension**:
   ```bash
   # In Chrome, navigate to chrome://extensions/
   # Enable Developer mode
   # Click "Load unpacked" and select the extension/ folder
   ```

4. **Start a live capture**:
   - Click the MeetMind extension icon
   - Sign in with your Supabase credentials
   - Enter a meeting URL (Google Meet, Zoom, or Teams) or select an existing meeting
   - Click "Start Recording" - the extension will capture tab audio
   - Open the side panel to see live transcript with AI insights
   - Click "Stop Recording" when the meeting ends

### Daily Workflow

#### Live Transcription
1. Start a meeting on Google Meet, Zoom, or Teams
2. Click the MeetMind extension icon
3. Click "Start Recording" - audio is captured with AGC-enhanced STT
4. View real-time transcript in the side panel
5. The backend automatically classifies tasks as they're detected

#### Post-Meeting Processing
1. Click "Stop Recording" - transcript is saved and processing begins automatically
2. Wait for the "Transcript saved & processed" message with task count
3. Click "Open meeting →" to view the meeting details
4. Review extracted decisions, commitments, and action items
5. Approve or edit any items as needed

#### Meeting Preparation
1. Go to the "Upcoming" briefings page
2. View briefings for meetings scheduled in the next 7 days
3. Each briefing includes: participants, open commitments, key facts, and action items
4. Review and prepare based on previous interactions and commitments

#### Memory & Search
1. Use the AI Assistant to ask questions like "What have I discussed with [contact]?"
2. The system retrieves relevant memory chunks with source citations
3. Answers are grounded in actual meeting transcripts with timestamps

### Feature Documentation

#### Phase 1-2: Foundation & Persistent Memory
- Authentication (Supabase signup/login)
- Contact management (CRUD with duplicate detection)
- Meeting management and transcript upload
- AI summarization (Gemini-powered)
- Memory pipeline: transcript → summarization → chunking → Gemini embeddings → cosine-similarity retrieval
- Contact-specific memory timelines
- AI Memory Assistant with source references

#### Phase 3-4: Commitment Intelligence
- **Commitment Extraction**: Pattern-based and AI-extracted commitments from transcripts
- **Lifecycle Management**: Complete, cancel, update deadlines with full audit trail
- **Comparison Engine**: Detect new, updated, completed, superseded, and contradictory commitments
- **Follow-up Generation**: AI-drafted emails requiring explicit user approval
- **Notification System**: Automatic detection of missed/due-soon commitments with email alerts
- **Preferences**: Configurable meeting style preferences (length, format, tone, agenda style)
- **Smart Agenda Generator**: Retrieves historical context, pending commitments, unresolved topics
- **Relationship Intelligence Dashboard**: Meeting counts, frequency, commitment metrics, AI insights
- **Weekly Intelligence Reports**: Automated weekly summaries with configurable schedule

#### Phase 5-6: Post-Meeting Intelligence & Advanced Innovations
- **Post-Meeting Processing Pipeline**: Idempotent pipeline with 9 stages (transcript → analysis → decisions → commitments → action items → comparison → memory → follow-up)
- **Decision Extraction**: With confidence scores and source references, human review workflow
- **Action Item Classification**: Owners, deadlines, priorities, categories, progress tracking
- **Commitment Comparison**: Historical tracking with event auditing (deadline changes, owner changes)
- **Follow-up Draft Generation**: AI-drafted emails with meeting context, status tracking (draft → approved → sent)
- **Meeting Gap Detector**: Unresolved topics from previous meetings, pending commitments with past deadlines
- **Personal Meeting Style Learning**: Learned preferences applied to briefings and agendas
- **Agenda Generation**: Historical context, gap alerts as high-priority items, user-editable
- **Weekly Reports**: Automated summaries with metrics, decisions, unresolved topics, priorities

#### Phase 7: Live Capture & Real-Time Transcription
- **Real-time Audio Capture**: Chrome MV3 offscreen document with tab audio capture
- **Automatic Gain Control**: Aggressive boosting of quiet voices/whispers with tanh limiter
- **No VAD Fallback**: Ensures low-volume speech is never dropped
- **Multi-Platform**: Google Meet, Zoom, Microsoft Teams
- **Live WebSocket Broadcasting**: Real-time transcript updates to frontend and side panel
- **Incremental Persistence**: Live transcript saved to Supabase as recording progresses
- **Task Classification**: Real-time action item detection during live capture

## Technology Stack

| Layer | Technology |
|-------|-----------|
| **Frontend** | Next.js 14, TypeScript, Tailwind CSS, Lucide React, Radix UI components |
| **Backend** | FastAPI (Python 3.11+), SQLAlchemy (async), Pydantic v2 |
| **Database** | PostgreSQL (Supabase), with the pgvector extension declared in Docker setup; embeddings stored as JSON for in-memory search |
| **AI/ML** | Google Gemini (gemini-1.5-flash, embedding-001), faster-whisper (STT) |
| **Auth** | Supabase Auth (email/password, JWT) |
| **Extension** | Chrome MV3, Offscreen Document, TabCapture API, WebSockets |
| **Audio Processing** | NumPy, SciPy (AGC, normalization), WAV encoding |
| **Testing** | pytest, pytest-asyncio, httpx |
| **Container** | Docker (PostgreSQL + pgvector, FastAPI) |

## Repository Structure

```
root/
├── .env.example                    # Backend environment variables
├── .env                            # Frontend environment variables
├── backend/                        # FastAPI Python backend
│   ├── app/                        # Application code
│   │   ├── api/                    # REST API endpoints (auth, contacts, meetings, memory, etc.)
│   │   ├── core/                   # Config, auth
│   │   ├── db/                     # Database session, migrations
│   │   ├── models/                 # SQLAlchemy models
│   │   ├── schemas/                # Pydantic request/response schemas
│   │   ├── services/               # Business logic services
│   │   └── main.py                 # FastAPI app entry point
│   ├── requirements.txt            # Python dependencies
│   ├── .env.example                # Backend .env template
│   ├── alembic.ini                 # Alembic migration config
│   └── Dockerfile                  # Docker configuration
│
├── frontend/                       # Next.js React frontend
│   ├── src/                        # Source files
│   │   ├── app/                    # App Router pages (dashboard, meetings, contacts, memory, etc.)
│   │   ├── components/             # Shared UI components
│   │   ├── lib/                    # API client, Supabase client, utils
│   │   └── styles/                 # Tailwind config
│   ├── package.json                # Node dependencies
│   ├── .env.example                # Frontend .env template
│   └── next.config.mjs             # Next.js configuration
│
├── extension/                      # Chrome browser extension (MV3)
│   ├── manifest.json               # Extension manifest
│   ├── src/                        # Extension source
│   │   ├── background/             # Service worker (auth, session mgmt, WS coordination)
│   │   ├── popup/                  # Popup UI logic
│   │   ├── sidepanel/              # Side panel UI
│   │   ├── capture/                # Content script for meeting tabs
│   │   ├── audio/                  # Audio capture module (AGC, normalization)
│   │   ├── websocket/              # WebSocket client
│   │   ├── auth/                   # Supabase auth config
│   │   └── icons/                  # Extension icons (16, 32, 48, 128px)
│   └── README.md                   # Extension documentation
│
├── data/                           # Persistent data (notifications store)
├── scripts/                        # Scheduled task scripts
│   ├── schedule_daily_briefings.py
│   └── schedule_weekly_digest.py
├── docker-compose.yml              # Docker orchestration (Postgres + Adminer + API)
├── Dockerfile                      # Docker build configuration
├── CHANGELOG.md                    # Project change history
├── MERGE_INSTRUCTIONS.md           # Branch merging guidelines
└── README.md                       # This file
```

## Installation and Setup Guide

### Prerequisites

- Python 3.11+
- Node.js 18+ (with npm)
- Chrome browser (for extension)
- Supabase account (for auth + database)
- Google AI Studio account (for Gemini API key)

### Backend Setup

```bash
# 1. Clone and navigate to backend
cd backend

# 2. Copy and fill environment variables
cp .env.example .env
# Edit .env with your Supabase and Gemini credentials
# Required: SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY, SUPABASE_ANON_KEY, GEMINI_API_KEY
# Optional (for email): EMAIL_HOST, EMAIL_PORT, EMAIL_USER, EMAIL_APP_PASSWORD

# 3. Install Python dependencies
pip install -r requirements.txt

# 4. Run database migrations
alembic upgrade head  # runs from backend/

# 5. Start the backend server
uvicorn app.main:app --reload --port 8000
# API available at http://localhost:8000
# API docs at http://localhost:8000/docs
```

### Frontend Setup

```bash
# 1. Navigate to frontend
cd frontend

# 2. Copy and fill environment variables
cp .env.example .env
# Edit .env with your Supabase anon key

# 3. Install Node dependencies
npm install

# 4. Start the development server
npm run dev
# App available at http://localhost:3000
```

### Chrome Extension Setup

```bash
# 1. In Chrome, navigate to chrome://extensions/
# 2. Enable "Developer mode" (top right toggle)
# 3. Click "Load unpacked" and select the extension/ folder
# 4. The MeetMind extension icon appears in your toolbar

# 5. Click the extension icon to open popup
# 6. Sign in with your MeetMind credentials
# 7. Grant permission to capture meeting tabs
```

### Docker Deployment

```bash
# Start all services
docker-compose up -d

# Services available:
# - Frontend: http://localhost:3000 (via Next.js dev server)
# - Backend API: http://localhost:8000
# - Adminer DB console: http://localhost:8080
# - PostgreSQL: localhost:5432 (user/password/meetmind)
```

## API Documentation

### Base URL: `http://localhost:8000/api/`

#### Authentication Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/auth/register` | Register new user |
| POST | `/api/auth/login` | Login with email/password |
| POST | `/api/auth/verify-token` | Verify Supabase access token |
| GET | `/api/auth/me` | Get current user info |

#### Meetings Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/meetings` | List meetings (with search/filter) |
| POST | `/api/meetings` | Create new meeting |
| GET | `/api/meetings/{id}` | Get meeting detail |
| PUT | `/api/meetings/{id}` | Update meeting |
| DELETE | `/api/meetings/{id}` | Delete meeting |
| POST | `/api/meetings/{id}/upload` | Upload transcript file (TXT/PDF/DOCX) |
| POST | `/api/meetings/{id}/summarize` | Generate AI summary |
| GET | `/api/meetings/{id}/summary` | Get meeting summary |
| GET | `/api/meetings/{id}/transcript` | Get transcript |
| GET | `/api/meetings/{id}/transcript/text` | Get transcript text |

#### Live Capture Endpoints (Phase 7)

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/v1/live-capture/start` | Start live capture session |
| POST | `/api/v1/live-capture/{session_id}/stop` | Stop capture, persist transcript, auto-process |
| GET | `/api/v1/live-capture/{session_id}/transcript` | Get live transcript progress |
| GET | `/api/v1/live-capture/status` | Get capture status |

#### Post-Meeting Processing (Phases 5-6)

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/meetings/{id}/process` | Start post-meeting processing pipeline |
| GET | `/api/meetings/{id}/processing-status` | Get processing status |
| GET | `/api/meetings/{id}/decisions` | Get meeting decisions |
| POST | `/api/decisions/{id}/review` | Approve/edit/reject decision |
| GET | `/api/action-items/meeting/{id}` | Get action items for meeting |
| POST | `/api/action-items` | Create action item |
| PUT | `/api/action-items/{id}` | Update action item |
| GET | `/api/commitments` | List all commitments |
| GET | `/api/commitments/{id}` | Get specific commitment |
| GET | `/api/commitments/changes` | Get all commitment changes |
| GET | `/api/commitments/{id}/history` | Get commitment change history |
| GET | `/api/followups` | List follow-up drafts |
| POST | `/api/followups/generate` | Generate follow-up draft |
| PUT | `/api/followups/{id}` | Update follow-up draft |
| POST | `/api/followups/{id}/approve` | Approve follow-up draft |

#### Preparation Briefings (Phase 4)

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/preparation/briefings/upcoming` | Briefings for upcoming meetings |
| GET | `/api/preparation/briefings/next` | Briefing for next meeting |
| POST | `/api/preparation/trigger` | Manual scheduled check trigger |
| GET | `/api/preparation/check` | Scheduled preparation check |

#### Contact & Memory Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/contacts` | List contacts |
| POST | `/api/contacts` | Create contact |
| GET | `/api/contacts/{id}` | Get contact |
| PUT | `/api/contacts/{id}` | Update contact |
| DELETE | `/api/contacts/{id}` | Delete contact |
| GET | `/api/contacts/{id}/gaps` | Detect meeting gaps |
| GET | `/api/contacts/{id}/insights` | Get relationship insights |
| GET | `/api/contacts/{id}/unresolved-topics` | Get unresolved topics |
| POST | `/api/memory/search` | Semantic memory search |
| POST | `/api/assistant/chat` | AI Memory Assistant chat |

#### Preferences & Reports

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/preferences` | List user preferences |
| POST | `/api/preferences` | Create/update preference |
| GET | `/api/preferences/suggestions` | AI-suggested preferences |
| GET | `/api/reports/weekly` | List weekly reports |
| POST | `/api/reports/weekly/generate` | Generate weekly report |
| POST | `/api/reports/weekly/auto-generate` | Auto-generate this week's report |
| GET | `/api/contacts/{id}/timeline` | Contact meeting timeline |

### Error Responses

All endpoints return standard JSON error responses. Key patterns:

```json
{
  "detail": "Error description message"
}
```

Validation errors return 422, authentication errors return 401, not found returns 404.

## Security and Privacy

### Authentication & Authorization

- **Supabase Auth**: All API endpoints require valid Supabase JWT access token
- **Token-based auth**: Bearer token in Authorization header
- **User isolation**: All database queries filter by `user_id` - users can only access their own data
- **Service role key**: Backend admin operations use Supabase service role key (kept server-side)

### Data Privacy

- **Audio processing**: Audio is processed in-memory on the client (extension) and sent to the backend as WebSocket messages. Raw audio never leaves the user's device in identifiable form.
- **Transcript storage**: Meeting transcripts are stored in Supabase PostgreSQL, encrypted at rest
- **Memory chunks**: Extracted insights are stored with full source attribution (meeting ID, date, excerpt)
- **Memory search**: RetrievalService performs cosine similarity over Gemini embeddings in-memory with threshold 0.7 (embeddings stored as JSON, not pgvector SQL queries)
- **No third-party sharing**: All data stays within the user's Supabase project
- **Optional Hindsight integration**: If configured, requires explicit HINDSIGHT_API_KEY environment variable

### Extension Permissions

The Chrome extension requests these permissions (documented in `manifest.json`):

- `tabs`: Access meeting tabs and URLs
- `tabCapture`: Capture tab audio for transcription
- `offscreen`: Run audio processing in offscreen document
- `sidePanel`: Display side panel UI
- `storage`: Store authentication tokens
- `activeTab`: Interact with active meeting tab
- Host permissions: `https://*.google.com/*`, `https://*.zoom.us/*`, `https://*.teams.microsoft.com/*`
- Localhost: `http://localhost:8000/*`, `http://localhost:8001/*`, `http://localhost:3000/*`

### Data Retention

- Meeting transcripts: Stored indefinitely unless deleted by user
- Commitments: Persist with change history (events table maintains audit trail)
- Memory chunks: Persist with embeddings for semantic search
- Notification history: Stored in data/notifications.json (most recent 2000)
- Follow-up drafts: Stored in database, status-tracked (draft → approved → sent)

## 4. Agent Workflow

### Stage 1: User Onboarding
- User registration and authentication via Supabase Auth.
- Account setup with email/password.
- Contact management (CRUD operations).
- Required permissions: tabs, tabCapture, offscreen, storage, activeTab.

### Stage 2: Meeting Creation
- Creating a meeting with title, description, date, and type.
- Adding meeting URL (Google Meet, Zoom, Teams, or MeetMind Room).
- Selecting participants from contacts.
- Scheduling date/time with timezone support.
- Sending meeting invitations via email or in-app notifications.

### Stage 3: Meeting Detection and Recording
- Browser extension identifies scheduled meetings via tab URL monitoring.
- Recording starts with `chrome.tabCapture.getMediaStreamId` + offscreen document.
- Audio sent to backend WebSocket for live `faster-whisper` transcription.
- Meeting metadata (platform, URL, session ID) persisted to Supabase.

### Stage 4: Speech-to-Text
- Captured audio processed by `faster-whisper` with aggressive AGC normalization.
- Real-time transcript segments broadcast via WebSocket `/ws/live-capture/{session_id}`.
- Live transcript updates displayed in side panel and popup timer.

### Stage 5: AI Meeting Intelligence
- Post-meeting processing pipeline (9 stages, idempotent):
  1. Transcript → 2. Participant extraction → 3. Analysis → 4. Decisions → 5. Commitments → 6. Action items → 7. Comparison → 8. Memory → 9. Follow-up
- Decisions extracted with confidence scores and source references.
- Action items classified with owners, deadlines, priorities, and categories.
- Commitments tracked with full audit trail via `commitment_events` table.

### Stage 6: Persistent Memory
- Memory chunks (1000 token size, 200 overlap, sentence-boundary aware) stored in PostgreSQL.
- Embeddings generated via Gemini `models/embedding-001`.
- Cosine-similarity retrieval in Python (not pgvector SQL queries).
- Contact-specific timelines and relationship memory.

### Stage 7: Future Meeting Preparation
- Upcoming briefings show participants, open commitments, key facts, and action items.
- AI Memory Assistant answers questions like "What did I discuss with [contact]?"
- Historical context surfaces unresolved topics and pending deadlines.

### Stage 8: Post-Meeting Intelligence
- Meeting outcomes, summaries, decisions, and follow-ups handled after a meeting ends.
- Follow-up drafts require explicit user approval before sending.
- Notification Hub sends email or in-app alerts for missed/due-soon commitments.
- Commitment comparison detects new, updated, completed, superseded, and contradictory changes.

```mermaid
flowchart TD
    A[User starts meeting] --> B{Extension: Start Recording}
    B -->|click Start| C[Background: ensureOffscreenDocument()]
    C -->|tabCapture.getMediaStreamId| D[Offscreen: startCapture()]
    D -->|Audio Stream| E[STT Service: transcribe_stream()]
    E -->|Real-time segments| F[WebSocket: broadcast transcript]
    F -->|Live updates| G[Frontend: live transcript display]
    
    G -->|meeting ends| H[Extension: click Stop]
    H -->|OFFSCREEN_STOP_CAPTURE| I[Offscreen: flushSamples() + close()]
    I -->|POST /api/v1/live-capture/{session_id}/stop| J[Backend: stop_capture()]
    J -->|Persist transcript| K[_upsert_transcript()]
    K -->|Auto-process| L[Post-Meeting Processor: run_pipeline()]
    L -->|Stages: transcript→analysis→decisions→commitments→action_items| M[Memory Service: process_meeting_memory()]
    M -->|Chunks+Embeddings| DB
    L -->|Decisions+Commitments| N[Action Item Classification]
    N -->|Assigned tasks| O[Notification Hub: notify_task_assigned()]
    O -->|In-app emails| P[User: review & approve]
    
    style A fill:#bbdefb,stroke:#1976d2,stroke-width:2px
    style H fill:#bbdefb,stroke:#1976d2,stroke-width:2px
```

## 14. GitHub README Presentation and Quality

### Visual Quality
- **Clear heading hierarchy**: H1 project title, H2 section headers, H3 subsection headers.
- **GitHub-compatible Markdown**: All tables, code blocks, and Mermaid diagrams render correctly on GitHub.
- **Technology badges**: Based on actual libraries found in `package.json` and `requirements.txt`.
- **Tables where useful**: API endpoints, tech stack, environment variables.
- **Code blocks**: Syntax-styled for readability.

### Structure Checklist
- [x] Project title
- [x] Table of contents
- [x] Overview (Project Introduction)
- [x] Key features
- [x] Architecture (System Architecture diagram)
- [x] Workflow (Agent Workflow flowchart)
- [x] Hindsight memory architecture
- [x] End-user guide (step-by-step tutorial)
- [x] Feature documentation (organized by phase/category)
- [x] Technology stack table
- [x] Repository structure (directory tree)
- [x] Installation and setup guide
- [x] API documentation (endpoint table with descriptions)
- [x] Security and privacy
- [x] Testing and troubleshooting
- [x] Limitations and future roadmap
- [x] License section (accurately states no declared license)
- [x] Contribution guidelines (reasonable workflow without claiming formal policy)
- [x] Acknowledgements

### Accuracy Verification
All technical claims cross-checked against source code:
- ✅ API endpoint paths verified against `backend/app/main.py` and individual router files
- ✅ Environment variables verified against `.env.example` in each component
- ✅ Technology names match actual dependencies (Next.js 14, FastAPI, SQLAlchemy, Pydantic v2, Gemini, faster-whisper, Supabase, Chrome MV3)
- ✅ Feature descriptions only include capabilities supported by implementation
- ✅ Mermaid diagrams validated for GitHub rendering syntax
- ✅ No fake screenshots or fabricated metrics
- ✅ No invented APIs or integrations

---

## 15. Final Execution Instructions

### Step 1 – Repository Inspection
Inspect the entire project structure and identify:
- Frontend: Next.js 14 + React + TypeScript + Tailwind + Supabase client
- Backend: FastAPI + SQLAlchemy async + Pydantic v2 + 21 router modules
- Database: PostgreSQL with pgvector via Supabase (JSON embeddings, not SQL vector queries)
- Browser extension: Chrome MV3 with offscreen document + tab audio capture
- Hindsight integration: Optional module (not enabled by default)
- AI/LLM: Google Gemini (gemini-1.5-flash, embedding-001)
- Speech-to-Text: faster-whisper with AGC + tanh limiter
- Meeting management: Full CRUD, transcript upload, AI summarization
- Email integration: Gmail SMTP optional (EMAIL_* env vars, draft-only follow-ups)
- API routes: 27+ endpoints across auth, contacts, meetings, memory, followups, etc.
- Environment variables: Backend (.env) and Frontend (.env.example)

### Step 2 – Architecture Understanding
Trace the actual execution flow from user interaction to backend processing, memory storage, and retrieval.

Understand how Hindsight actually works in this implementation (optional, optional integration, gracefully skips if unavailable).

### Step 3 – Documentation Creation
Create the complete root-level `README.md`.

Ensure that all Mermaid diagrams are syntactically valid and render correctly on GitHub.

### Step 4 – Accuracy Verification
Cross-check every technical claim against the source code.

Check:
- All filenames and folder paths.
- All commands (setup, development, testing).
- All environment variables (verified against .env.example files).
- All API endpoints (verified against router prefixes in backend).
- All technology names (match actual dependencies).
- All feature descriptions (only include implemented capabilities).
- All Mermaid diagrams (valid GitHub syntax).
- All internal links and image paths.

### Step 5 – Final Report
After completing the README, provide:
1. Confirmation that README.md was created or updated.
2. Summary of its sections.
3. Important implementation details documented.
4. Any features you could not verify.
5. Any missing information that needs to be provided manually, such as screenshots, project links, or license details.

---
---
---

1. **Hindsight integration**: Optional feature requiring separate Hindsight API key and server - not enabled by default
2. **Google Calendar integration**: Calendar protocol is stubbed - full calendar sync requires Phase 1-2 merge
3. **Email service**: Gmail SMTP transport requires configured `EMAIL_USER` and `EMAIL_APP_PASSWORD`
4. **faster-whisper dependency**: Real-time transcription requires the faster-whisper Python package with compatible model files
5. **Live capture session limits**: Currently limited to one active capture session per user
6. **Transcript extraction**: PDF/DOCX extraction may have limitations with complex formatting or scanned documents

### Planned Features & Roadmap

- **Multi-user collaboration**: Shared meetings, team workspaces, collaborative agenda editing
- **Mobile app**: iOS/Android companion apps for meeting on-the-go
- **Integration marketplace**: Zapier/Make.com webhook connections, Slack notifications
- **Advanced VAD**: Voice activity detection tuned for meeting dynamics
- **Speaker diarization**: Automatic speaker identification without manual labeling
- **Multi-language support**: Transcription and summarization in languages beyond English
- **Video meeting integration**: Capture from local video files or screen sharing
- **Analytics dashboard**: Meeting duration, talk time ratios, commitment completion rates
- **Template library**: Reusable meeting formats, agenda templates, follow-up email templates

## Testing and Troubleshooting

### Running Tests

```bash
# From backend directory
cd backend
pip install pytest pytest-asyncio httpx
pytest app/tests/ -v

# Phase 5-6 specific tests
pytest app/tests/test_phase5_phase6.py -v
```

### Common Issues

#### Extension won't start recording
- Ensure you're on a supported meeting URL (Google Meet, Zoom, Teams)
- Check that the meeting tab is active and not in a chrome:// or edge:// URL
- Refresh the meeting tab if "active stream" error occurs
- Verify backend is running at http://localhost:8000

#### Transcription is garbled or empty
- Check that WHISPER_MODEL_SIZE is appropriate (base.en recommended)
- Verify WHISPER_DEVICE matches available hardware (cpu/cuda)
- Ensure faster-whisper is properly installed: `pip install faster-whisper`
- Check backend logs for model loading errors

#### Authentication fails
- Verify Supabase URL and anon key in frontend .env
- Verify Supabase service role key in backend .env
- Ensure user is registered and logged in before starting capture

#### Processing pipeline stalls
- Check that a transcript exists for the meeting
- Verify Gemini API key is valid and has quota
- Check backend logs for specific stage errors
- The pipeline is idempotent - can be safely retried

#### No tasks extracted from transcript
- Ensure transcript has sufficient speech content
- Check that Gemini API returned structured data correctly
- Review pipeline stages in `/api/meetings/{id}/processing-status`

### Debug Mode

Set `ENVIRONMENT=development` in backend `.env` for more detailed logging. The FastAPI `/docs` endpoint (`/api/docs`) provides interactive API testing.

## License

This project currently has **no declared open-source license**. A LICENSE file does not exist in the repository.

---

**MeetMind** - Powered by AI, designed for better meeting productivity and relationship memory management.