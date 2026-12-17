# Changelog

All notable changes to the Meeting Prep Agent project are documented here.

## [0.1.0] - Phase 3-4 Implementation

### Added - Phase 3: Commitment Intelligence

- **Commitment Models** (`backend/commitment_models.py`)
  - `Commitment` model for tracking promises and deadlines
  - `CommitmentRole` enum (proactive, reactive, acknowledgment)
  - `CommitmentStatus` enum (active, completed, cancelled, missed, changed)
  - `CommitmentSource` for traceability to meeting transcripts
  - `CommitmentChange` for tracking modifications
  - `CommitmentMonitor` for aggregated views

- **Commitment Service** (`backend/commitment_service.py`)
  - Intent-based commitment extraction from transcripts
  - Pattern-based extraction as fallback
  - Commitment lifecycle management (complete, cancel, update deadlines)
  - Duplicate detection using fuzzy matching
  - In-memory and database-ready storage

- **Commitment Routes** (`backend/commitment_routes.py`)
  - `POST /commitments/extract` - Extract from transcript
  - `POST /commitments` - Create manual commitment
  - `GET /commitments/{id}` - Get specific commitment
  - `GET /commitments/contact/{id}` - Get contact's commitments
  - `PUT /commitments/{id}/complete` - Mark completed
  - `PUT /commitments/{id}/cancel` - Mark cancelled
  - `PATCH /commitments/{id}` - Update details
  - `GET /commitments/monitor/{contact_id}` - Get monitor view
  - `GET /commitments/upcoming` - Get upcoming deadlines
  - `GET /commitments/overdue` - Get overdue commitments

- **Notification System**
  - `backend/notification_service.py` - Commitment monitoring and alerts
  - Automatic detection of missed/due soon commitments
  - Email and push notification transports

- **Database Schema** (`backend/db/schemas.py`, `backend/db/migrations.py`)
  - PostgreSQL tables for commitments, sources, changes, notifications
  - pgvector embeddings support for semantic search
  - Full migration scripts

### Added - Phase 4: Automatic Meeting Preparation

- **Preparation Service** (`backend/preparation_service.py`)
  - Meeting briefing generation from calendar events
  - Participant context aggregation
  - Open commitment tracking for meetings
  - Recent email integration

- **Preparation Routes** (`backend/preparation_routes.py`)
  - `POST /preparation/briefing` - Generate briefing for meeting
  - `GET /preparation/briefings/upcoming` - Briefings for upcoming meetings
  - `GET /preparation/briefings/next` - Next meeting briefing
  - `GET /preparation/scheduled/check` - Manual scheduled check
  - `GET /preparation/scheduled/weekly` - Weekly digest

- **Scheduler Integration** (`scripts/schedule_daily_briefings.py`, `scripts/schedule_weekly_digest.py`)
  - Cron-compatible automation scripts
  - Daily and weekly briefing generation

- **Protocols for Phase 1-2 Integration** (`backend/interfaces.py`)
  - `ContactsAPI` protocol for contact management
  - `RetrievalAPI` protocol for semantic search
  - `MeetingAPI` protocol for meeting management
  - `CalendarAPI` protocol for Google Calendar integration
  - Stub implementations for development

### Infrastructure

- **Requirements** (`requirements.txt`)
  - FastAPI, SQLAlchemy, pgvector
  - python-jose, passlib for authentication
  - pytest for testing

- **Docker** (`Dockerfile`, `docker-compose.yml`)
  - PostgreSQL with pgvector extension
  - FastAPI backend container
  - Adminer for database management

- **Tests** (`tests/test_commitment_service.py`)
  - Unit tests for commitment extraction
  - Lifecycle management tests
  - Monitoring tests

## How to Merge Phases 1-2

When your friend's Phase 1-2 code is ready:

1. **Fetch their branches:**
   ```bash
   git fetch origin phase1-foundation:phase1-foundation
   git fetch origin phase2-memory:phase2-memory
   ```

2. **Merge Phase 1 (contacts, meetings, auth):**
   ```bash
   git merge phase1-foundation
   # Update stub implementations in backend/interfaces.py
   ```

3. **Merge Phase 2 (retrieval, embeddings):**
   ```bash
   git merge phase2-memory
   # Update stub implementations
   # Enable semantic search features
   ```

4. **Resolve any conflicts** and run tests

5. **Delete feature branch when done:**
   ```bash
   git checkout main
   git merge feature/commitment-prep-automation
   ```

## Dependencies

Phases 3-4 depend on these Phase 1-2 interfaces being implemented:

| Component | Required by | Status |
|-----------|-------------|--------|
| Contact CRUD | `ContactsAPI` | Stubbed |
| Meeting summaries | `MeetingAPI` | Stubbed |
| Semantic search | `RetrievalAPI` | Stubbed |
| Embeddings (pgvector) | Database | Schema ready |

The system works with stubs but will show reduced functionality until Phases 1-2 are merged.