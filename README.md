# MeetMind — AI-Powered Meeting Intelligence & Preparation Agent

**MeetMind** is an AI-powered Personal Meeting Intelligence Agent that captures live meetings, transcribes audio in real time, extracts decisions, commitments, and action items, and maintains persistent relationship memory across every interaction.

It consists of a **Next.js 14** web application, a **FastAPI** backend powered exclusively by **Supabase** (Auth + PostgREST API), **Google Gemini** for reasoning and embeddings, **faster-whisper** for local speech-to-text, and a **Chrome MV3 Extension** for real-time tab audio capture.

---

## Table of Contents

- [Core Capabilities](#core-capabilities)
- [System Architecture](#system-architecture)
- [Agent Workflow Flowchart](#agent-workflow-flowchart)
- [Memory & Retrieval Pipeline](#memory--retrieval-pipeline)
- [Technology Stack](#technology-stack)
- [Repository Structure](#repository-structure)
- [Setup & Installation](#setup--installation)
- [API Overview](#api-overview)
- [Security & Privacy](#security--privacy)
- [Testing & Troubleshooting](#testing--troubleshooting)
- [Limitations & Roadmap](#limitations--roadmap)
- [License](#license)

---

## Core Capabilities

- **Live Meeting Capture & Transcription**: Chrome MV3 extension captures meeting tab audio via an Offscreen Document + AudioWorklet with Automatic Gain Control (AGC) and streams chunks over WebSocket to `faster-whisper`.
- **Real-Time Transcript Persistence**: Live transcript segments broadcast to both the web UI and extension side panel while persisting incrementally to Supabase.
- **Post-Meeting Intelligence Pipeline**: Automated, idempotent 9-stage pipeline extracting structured summaries, decisions, commitments, and 3-way classified action items (Assigned, Discussed, Milestones).
- **Persistent Relationship Memory**: Sentence-boundary chunking with Gemini embeddings stored in Supabase and searched via in-memory cosine similarity with source citations.
- **Commitment Lifecycle & Change Detection**: Tracks promises, deadlines, owners, postponements, and contradictions across meetings via an audit trail (`commitment_events`).
- **Pre-Meeting Briefings & Smart Agendas**: Auto-generates preparation briefings and personalized agendas using historical context, unresolved gaps, and learned user preferences.
- **Human-in-the-Loop Follow-Ups**: AI-drafted follow-up emails requiring explicit user approval before sending via Gmail SMTP.
- **Real-Time Notifications & Contact Messaging**: WebSocket-pushed notifications (`notification_hub.py`) for meeting invites, contact-to-account messages, and task assignments.

---

## System Architecture

MeetMind uses a **Supabase-only** architecture—no local or standalone PostgreSQL database server, `DATABASE_URL`, or `pgvector` SQL extensions are required. All backend persistence runs over HTTPS through `SupabaseAsyncSession` against the **Supabase PostgREST API**.

```mermaid
flowchart LR
    subgraph Clients["Client Surfaces"]
        direction TB
        Web["Web App<br/>Next.js 14 + TypeScript"]
        Ext["Chrome Extension MV3<br/>Popup + Side Panel"]
        Audio["Offscreen AudioWorklet<br/>TabCapture + AGC"]
        Ext -->|manages| Audio
    end

    subgraph API["FastAPI Backend (:8000)"]
        direction TB
        REST["REST Routers<br/>Auth · Contacts · Meetings · Tasks"]
        WSLive["WS /ws/live-capture/{session_id}"]
        WSNotif["WS /ws/notifications/{user_id}"]
        Adapter["SupabaseAsyncSession<br/>ORM-to-PostgREST Adapter"]
        REST --> Adapter
        WSLive --> Adapter
    end

    subgraph Intelligence["AI & Processing Engines"]
        direction TB
        STT["STTService<br/>faster-whisper"]
        Gemini["GeminiService<br/>Summaries · Extraction · Embeddings"]
        Pipeline["PostMeetingProcessor<br/>9-Stage Agent Pipeline"]
        NotifHub["NotificationHub<br/>In-App + Optional Gmail SMTP"]
        Pipeline --> Gemini
        Pipeline --> NotifHub
    end

    subgraph Cloud["Supabase Cloud"]
        direction TB
        SBAuth["Supabase Auth<br/>User Management"]
        SBDB[("Supabase Database<br/>21 Tables via PostgREST")]
    end

    Web -->|"HTTPS REST + JWT"| REST
    Web <-->|"Real-Time Alerts"| WSNotif
    Ext -->|"Token Sync + REST"| REST
    Audio -->|"PCM Audio Stream"| WSLive

    WSLive -->|"Audio Chunks"| STT
    STT -->|"Final Segments"| WSLive
    REST -->|"Trigger / Auto-Process"| Pipeline
    Pipeline --> Adapter

    REST -->|"Auth Calls"| SBAuth
    Adapter -->|"HTTPS (supabase-py)"| SBDB
    NotifHub -->|"Push Events"| WSNotif

    style Clients fill:#e3f2fd,stroke:#1565c0,stroke-width:2px,color:#0d47a1
    style API fill:#e8f5e9,stroke:#2e7d32,stroke-width:2px,color:#1b5e20
    style Intelligence fill:#f3e5f5,stroke:#6a1b9a,stroke-width:2px,color:#4a148c
    style Cloud fill:#fff3e0,stroke:#e65100,stroke-width:2px,color:#bf360c
```

---

## Agent Workflow Flowchart

The end-to-end flow of the MeetMind agent—from user onboarding and pre-meeting preparation through live capture and post-meeting memory & follow-up automation:

```mermaid
flowchart TD
    Start(["User Opens MeetMind"]) --> Auth{"Authenticated?"}
    Auth -->|"No"| Login["Sign Up / Log In<br/>Supabase Auth + JWT"]
    Login --> Dashboard
    Auth -->|"Yes"| Dashboard["Dashboard & Upcoming Briefings"]

    subgraph Prep["1. Preparation & Scheduling"]
        direction TB
        Dashboard --> Contacts["Manage Contacts<br/>CRUD + Relationship Timeline"]
        Dashboard --> Schedule["Create Meeting<br/>Date/Time · Timezone · Link · Participants"]
        Schedule --> Briefing["Pre-Meeting Agent<br/>Briefing + Smart Agenda + Gap Alerts"]
        Contacts --> Briefing
    end

    subgraph Live["2. Live Capture & Real-Time STT"]
        direction TB
        Briefing --> JoinMeet["Join Google Meet / Zoom / Teams"]
        JoinMeet --> StartExt["Extension: Start Recording<br/>Auto-Synced Auth Token"]
        StartExt --> Capture["Offscreen TabCapture<br/>AudioWorklet + AGC Boost"]
        Capture -->|"WebSocket PCM"| Whisper["STTService: faster-whisper<br/>Real-Time Transcription"]
        Whisper --> Broadcast["Broadcast to Side Panel & Web UI"]
        Broadcast --> LiveSave[("Incremental Transcript Save<br/>Supabase transcripts table")]
        Whisper --> LiveTasks["Real-Time Task Detection"]
    end

    subgraph Post["3. Post-Meeting Intelligence Pipeline"]
        direction TB
        LiveSave -->|"Click Stop Recording"| StopCap["POST /live-capture/{id}/stop<br/>Flush Audio & Finalize Transcript"]
        StopCap --> RunPipe["PostMeetingProcessor (9 Stages)"]
        RunPipe --> Extract["Gemini Extraction<br/>Summary · Decisions · Commitments"]
        Extract --> Classify["3-Way Task Classification<br/>Assigned · Discussed · Milestones"]
        Extract --> Compare["CommitmentChangeDetector<br/>New · Updated · Completed · Contradictory"]
        Extract --> MemBuild["MemoryService<br/>Sentence Chunks + Gemini Embeddings"]
        MemBuild --> StoreSB[("Persist All Entities<br/>Supabase PostgREST")]
        Classify --> Notify["NotificationHub<br/>Task & Invite Alerts"]
        Extract --> FollowUp["Generate Follow-Up Email Draft"]
        FollowUp --> Approve{"User Approves Draft?"}
        Approve -->|"Approved"| SendEmail["Send via Gmail SMTP"]
        Approve -->|"Edit / Reject"| ReviewUI["Post-Meeting Review UI"]
    end

    StoreSB -.->|"Feeds Future Context"| Briefing

    style Prep fill:#e3f2fd,stroke:#1565c0,stroke-width:2px,color:#0d47a1
    style Live fill:#fff3e0,stroke:#ef6c00,stroke-width:2px,color:#e65100
    style Post fill:#e8f5e9,stroke:#2e7d32,stroke-width:2px,color:#1b5e20
```

---

## Memory & Retrieval Pipeline

MeetMind stores meeting chunks and Gemini embedding vectors in Supabase and performs cosine-similarity ranking in Python inside `RetrievalService` (`backend/app/services/retrieval_service.py`) without requiring `pgvector` SQL extensions or direct Postgres connections.

```mermaid
flowchart LR
    T["Meeting Transcript & Summary"] -->|"Sentence-Boundary Chunking"| MC["MemoryChunk Records"]
    MC -->|"Gemini Embedding API"| ME["MemoryEmbedding Vectors"]
    ME -->|"Supabase PostgREST"| DB[("Supabase Tables<br/>memory_chunks & memory_embeddings")]
    Q["User Question / Prep Query"] -->|"Embed Query"| RS["RetrievalService<br/>In-Memory Cosine Similarity"]
    DB -->|"Fetch User-Scoped Vectors"| RS
    RS -->|"Top Grounded Excerpts"| AI["AI Memory Assistant<br/>Cited Answers + Sources"]

    style T fill:#e3f2fd,stroke:#1565c0,stroke-width:2px
    style MC fill:#fff3e0,stroke:#ef6c00,stroke-width:2px
    style ME fill:#f3e5f5,stroke:#6a1b9a,stroke-width:2px
    style DB fill:#e8f5e9,stroke:#2e7d32,stroke-width:2px
    style RS fill:#e1f5fe,stroke:#0277bd,stroke-width:2px
```

> **Optional Hindsight Integration**: `backend/hindsight_integration.py` is an optional, disabled-by-default integration for the Hindsight OSS memory system. If `hindsight-client` and `HINDSIGHT_API_KEY` are not configured, MeetMind silently uses its built-in Gemini + Supabase memory pipeline.

---

## Technology Stack

| Layer | Technology |
|-------|-----------|
| **Frontend** | Next.js 14 (App Router), React 18, TypeScript, Tailwind CSS, Lucide React, Radix UI |
| **Backend** | FastAPI (Python 3.11+), Pydantic v2, Uvicorn |
| **Database & Persistence** | **Supabase** via `supabase-py` PostgREST REST API (`SupabaseAsyncSession` adapter — no PostgreSQL driver or `DATABASE_URL` required) |
| **Auth** | Supabase Auth (`service_role` + `anon` keys) + HS256 JWT sessions |
| **AI & Embeddings** | Google Gemini (`gemini-3.5-flash-lite`, `models/gemini-embedding-001`) |
| **Speech-to-Text** | `faster-whisper` (local/offline STT) + fallback mock mode when uninstalled |
| **Chrome Extension** | Manifest V3, Offscreen Document, AudioWorklet, TabCapture API, WebSockets |
| **File Extraction** | PyMuPDF (`pymupdf`), `python-docx` (TXT, PDF, DOCX) |
| **Notifications** | In-app WebSocket `NotificationHub` (`backend/data/notifications.json`) + optional Gmail SMTP |
| **Testing** | `pytest`, `pytest-asyncio`, `httpx` |

---

## Repository Structure

```text
Meeting-Prep-Agent/
├── backend/
│   ├── app/
│   │   ├── api/                      # FastAPI routers (auth, contacts, meetings, memory,
│   │   │                             # assistant, dashboard, processing, decisions,
│   │   │                             # action_items, commitments, followups, gap_detector,
│   │   │                             # personalization, agenda, relationship_intelligence,
│   │   │                             # change_detection, weekly_reports, preparation,
│   │   │                             # capture, notifications)
│   │   ├── core/                     # Settings (config.py) & JWT auth (auth.py)
│   │   ├── db/
│   │   │   ├── base.py               # Supabase client & FastAPI get_db() dependency
│   │   │   └── supabase_session.py   # SupabaseAsyncSession (ORM-to-PostgREST adapter)
│   │   ├── models/models.py          # SQLAlchemy model definitions for all 21 tables
│   │   ├── schemas/schemas.py        # Pydantic v2 request/response schemas
│   │   ├── services/                 # Gemini, STT, capture, memory, retrieval,
│   │   │                             # post-meeting processor, agenda, gap detector,
│   │   │                             # notification hub, task utils, weekly reports
│   │   └── main.py                   # FastAPI entrypoint + WebSocket endpoints
│   ├── data/                         # Runtime notifications & local state
│   ├── notification_service.py       # Optional Gmail SMTP transport
│   ├── hindsight_integration.py      # Optional Hindsight memory integration
│   ├── requirements.txt              # Python dependencies
│   └── .env.example                  # Backend environment template
├── frontend/
│   ├── src/
│   │   ├── app/                      # Next.js App Router pages (dashboard, login, register,
│   │   │                             # contacts, meetings, transcripts, memory, assistant,
│   │   │                             # tasks, commitments/changes, preferences, reports/weekly)
│   │   ├── components/               # Navbar, Sidebar, UI primitives
│   │   ├── context/auth-context.tsx  # AuthProvider & useAuth (login/logout + tab sync)
│   │   └── lib/                      # API client (api.ts), Supabase client, task utils
│   ├── package.json
│   └── .env.example
├── extension/
│   ├── manifest.json                 # Chrome MV3 manifest
│   └── src/
│       ├── background/               # Service worker (auth sync, session mgmt, WS client)
│       ├── content/sync-auth.js      # Syncs localhost:3000 token to chrome.storage.local
│       ├── offscreen/                # Offscreen tab audio capture + AudioWorklet + AGC
│       ├── popup/                    # Extension popup UI (email/password, sync, capture)
│       └── sidepanel/                # Live transcript side panel
└── README.md
```

---

## Setup & Installation

### Prerequisites

- **Python 3.11+**
- **Node.js 18+** and `npm`
- **Supabase Project** (URL, legacy `service_role` JWT key, and `anon` JWT key)
- **Google Gemini API Key** (from [Google AI Studio](https://aistudio.google.com/apikey))
- **Google Chrome** (for the live capture extension)

### 1. Create Supabase Tables

Run the schema SQL in **Supabase Dashboard → SQL Editor → New query** to create the 21 MeetMind tables (`users`, `contacts`, `meetings`, `meeting_participants`, `transcripts`, `meeting_summaries`, `memory_chunks`, `memory_embeddings`, `conversation_sessions`, `conversation_messages`, `commitments`, `meeting_processing_jobs`, `decisions`, `action_items`, `commitment_events`, `followup_drafts`, `user_meeting_preferences`, `meeting_agendas`, `meeting_agenda_items`, `weekly_reports`, `contact_insights`).

> No local PostgreSQL server, `DATABASE_URL`, or `alembic upgrade head` is required.

### 2. Backend Setup

```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate  |  macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env
# Fill in backend/.env:
#   SUPABASE_URL=https://<your-project-ref>.supabase.co
#   SUPABASE_SERVICE_ROLE_KEY=<your-service-role-jwt>
#   SUPABASE_ANON_KEY=<your-anon-jwt>
#   GEMINI_API_KEY=<your-gemini-api-key>
#   SECRET_KEY=<random-jwt-secret>

uvicorn app.main:app --reload --port 8000
```

- Backend API: `http://localhost:8000`
- Interactive Swagger docs: `http://localhost:8000/docs`

### 3. Frontend Setup

```bash
cd frontend
npm install

cp .env.example .env
# Fill in frontend/.env:
#   NEXT_PUBLIC_SUPABASE_URL=https://<your-project-ref>.supabase.co
#   NEXT_PUBLIC_SUPABASE_ANON_KEY=<your-anon-jwt>
#   NEXT_PUBLIC_API_URL=http://localhost:8000

npm run dev
```

- Web App: `http://localhost:3000`

### 4. Chrome Extension Setup

1. Open `chrome://extensions/` in Google Chrome.
2. Enable **Developer mode** (top right).
3. Click **Load unpacked** and select the `extension/` directory.
4. Sign in on `http://localhost:3000` (the extension auto-syncs your token) or sign in directly with your email and password inside the extension popup.

---

## API Overview

Base URL: `http://localhost:8000`

| Category | Key Endpoints |
|----------|---------------|
| **Auth** | `POST /api/auth/register`, `POST /api/auth/login`, `POST /api/auth/logout`, `POST /api/auth/verify-token`, `GET /api/auth/me` |
| **Contacts & Messaging** | `GET/POST /api/contacts`, `GET/PUT/DELETE /api/contacts/{id}`, `GET /api/contacts/{id}/timeline`, `GET /api/contacts/{id}/gaps`, `GET /api/contacts/{id}/insights`, `POST /api/contacts/{id}/message` |
| **Meetings & Transcripts** | `GET/POST /api/meetings`, `GET/PUT/DELETE /api/meetings/{id}`, `POST /api/meetings/{id}/upload`, `GET /api/meetings/{id}/transcript/text`, `POST /api/meetings/{id}/summarize`, `GET /api/meetings/{id}/summary` |
| **Live Capture (WS + REST)** | `POST /api/v1/live-capture/start`, `POST /api/v1/live-capture/{session_id}/stop`, `GET /api/v1/live-capture/{session_id}/transcript`, `GET /api/v1/live-capture/status`, `WS /ws/live-capture/{session_id}` |
| **Post-Meeting & Tasks** | `POST /api/meetings/{id}/process`, `GET /api/meetings/{id}/processing-status`, `GET /api/meetings/{id}/decisions`, `POST /api/decisions/{id}/review`, `GET /api/action-items/meeting/{id}`, `POST /api/action-items`, `PUT /api/action-items/{id}` |
| **Commitments & Follow-ups** | `GET /api/commitments`, `GET /api/commitments/changes`, `GET /api/commitments/{id}/history`, `GET /api/followups`, `POST /api/followups/generate`, `POST /api/followups/{id}/approve`, `POST /api/followups/{id}/send` |
| **Memory & Assistant** | `POST /api/memory/search`, `GET /api/memory/meeting/{id}`, `GET /api/memory/contact/{id}`, `POST /api/assistant/chat` |
| **Preparation & Agendas** | `GET /api/preparation/briefings/upcoming`, `GET /api/preparation/briefings/next`, `POST /api/meetings/{id}/generate-agenda`, `GET /api/meetings/{id}/agenda` |
| **Preferences, Reports & Alerts** | `GET/POST /api/preferences`, `GET /api/preferences/suggestions`, `GET /api/reports/weekly`, `POST /api/reports/weekly/auto-generate`, `GET /api/notifications`, `WS /ws/notifications/{user_id}` |

---

## Security & Privacy

- **Supabase Auth & JWT Isolation**: Protected endpoints require a valid HS256 Bearer token and filter queries by `user_id`.
- **Server-Side Service Role**: `SUPABASE_SERVICE_ROLE_KEY` stays strictly in `backend/.env` and is never exposed to the browser or extension.
- **Fresh Per-Request Auth Clients**: Backend auth operations create stateless `supabase-py` clients (`persist_session=False`) so user logins never overwrite `service_role` privileges.
- **In-Memory Vector Search**: `RetrievalService` retrieves user-scoped embeddings over HTTPS via Supabase PostgREST and computes cosine similarity in Python.
- **Human-Approved Follow-Ups**: Follow-up drafts require explicit user approval (`draft` → `approved` → `sent`) before Gmail SMTP dispatch.

---

## Testing & Troubleshooting

### Running Backend Tests & Frontend Checks

```bash
# Backend tests
cd backend
pytest app/tests/ -v

# Frontend TypeScript check
cd frontend
npx tsc --noEmit
```

### Common Troubleshooting

- **Supabase `PGRST125` / `Invalid API key`**: Ensure `SUPABASE_URL` is the base project URL (`https://<project-ref>.supabase.co`, without `/rest/v1/`) and use Supabase's legacy JWT keys (`eyJ...`) for `supabase==2.8.0`.
- **Extension says `Not signed in`**: Click **Reload** on `chrome://extensions/`, or sign in directly inside the popup or click **Sync from MeetMind Tab** while `http://localhost:3000` is open.
- **Transcription uses fallback text**: Install `faster-whisper` in your backend virtualenv if you want local Whisper transcription instead of mock fallback mode.
- **Email follow-ups fail to send**: Configure `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_USER`, and `EMAIL_APP_PASSWORD` (Google App Password) in `backend/.env`.

---

## Limitations & Roadmap

### Current Limitations
1. **Hindsight integration**: Optional module (`backend/hindsight_integration.py`) disabled unless `hindsight-client` and `HINDSIGHT_API_KEY` are configured.
2. **Google Calendar sync**: Calendar connector protocol is stubbed; meetings are currently created/managed in MeetMind.
3. **Email delivery**: Gmail SMTP transport requires `EMAIL_USER` and `EMAIL_APP_PASSWORD`.
4. **Live transcription**: Requires `faster-whisper` installed locally for real speech-to-text; otherwise uses fallback stub output.

### Planned Roadmap
- Google Calendar two-way sync for automatic meeting ingestion
- Multi-user shared workspaces and collaborative agenda editing
- Speaker diarization improvements and multi-language Whisper support
- Analytics dashboard for meeting time and commitment completion rates

---

## License

This project currently has **no declared open-source license**. No `LICENSE` file exists in the repository.
