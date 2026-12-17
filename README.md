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