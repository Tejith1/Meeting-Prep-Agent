from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from app.core.config import settings
from app.db.base import engine, AsyncSessionLocal, init_db
from app.api import (
    auth, contacts, meetings, memory, assistant, dashboard,
    processing, decisions, action_items, commitments, followups,
    gap_detector, personalization, agenda, relationship_intelligence,
    change_detection, weekly_reports, preparation
)
import os

app = FastAPI(
    title="MeetMind API",
    description="AI-powered Personal Meeting Intelligence Agent with automatic meeting preparation",
    version="0.2.0",
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:3001", "*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register routers - Phase 1-4
app.include_router(auth.router)
app.include_router(contacts.router)
app.include_router(meetings.router)
app.include_router(memory.router)
app.include_router(assistant.router)
app.include_router(dashboard.router)

# Register routers - Phase 5 (Post-Meeting Intelligence)
app.include_router(processing.router)
app.include_router(decisions.router)
app.include_router(action_items.router)
app.include_router(commitments.router)
app.include_router(followups.router)

# Register routers - Phase 6 (Advanced AI Innovations)
app.include_router(gap_detector.router)
app.include_router(personalization.router)
app.include_router(agenda.router)
app.include_router(relationship_intelligence.router)
app.include_router(change_detection.router)
app.include_router(weekly_reports.router)

# Register routers - Phase 4 (Automatic Meeting Preparation) - NEW INTEGRATION
app.include_router(preparation.router)

# Serve uploaded files
os.makedirs("uploads", exist_ok=True)
app.mount("/uploads", StaticFiles(directory="uploads"), name="uploads")


@app.on_event("startup")
async def startup():
    await init_db()


@app.get("/")
async def root():
    return {"message": "MeetMind API", "version": "0.2.0", "phases": {
        "phase_1": "foundation-mvp (completed)",
        "phase_2": "persistent-memory (completed)",
        "phase_3": "commitment-intelligence (my work)",
        "phase_4": "meeting-preparation (my work)",
        "phase_5": "post-meeting-intelligence (friend's work)",
        "phase_6": "advanced-ai-innovations (friend's work)",
    }}


@app.get("/health")
async def health_check():
    return {"status": "healthy"}


@app.get("/api/docs-test")
async def docs_test():
    return {"endpoints": [
        # Phase 1-4
        "POST /api/auth/register",
        "POST /api/auth/login",
        "GET /api/contacts",
        "POST /api/contacts",
        "GET /api/contacts/{id}",
        "PUT /api/contacts/{id}",
        "DELETE /api/contacts/{id}",
        "GET /api/meetings",
        "POST /api/meetings",
        "GET /api/meetings/{id}",
        "POST /api/meetings/{id}/upload",
        "GET /api/meetings/{id}/summary",
        "POST /api/assistant/chat",
        "POST /api/memory/search",
        # Phase 5
        "POST /api/meetings/{id}/process",
        "GET /api/meetings/{id}/processing-status",
        "GET /api/meetings/{id}/decisions",
        "POST /api/decisions/{id}/review",
        "GET /api/action-items/meeting/{id}",
        "POST /api/action-items",
        "PUT /api/action-items/{id}",
        "GET /api/commitments",
        "GET /api/commitments/{id}",
        "GET /api/commitments/{id}/history",
        "GET /api/commitments/changes",
        "GET /api/followups",
        "POST /api/followups/generate",
        "PUT /api/followups/{id}",
        "POST /api/followups/{id}/approve",
        # Phase 6
        "GET /api/contacts/{id}/gaps",
        "GET /api/preferences",
        "POST /api/preferences",
        "PUT /api/preferences/{id}",
        "DELETE /api/preferences/{id}",
        "GET /api/preferences/suggestions",
        "POST /api/meetings/{id}/generate-agenda",
        "GET /api/meetings/{id}/agenda",
        "GET /api/agendas/{id}",
        "PUT /api/agenda-items/{id}",
        "GET /api/contacts/{id}/insights",
        "GET /api/contacts/{id}/unresolved-topics",
        "GET /api/commitments/changes",
        "GET /api/commitments/{id}/timeline",
        "GET /api/reports/weekly",
        "POST /api/reports/weekly/generate",
        "POST /api/reports/weekly/auto-generate",
        # Phase 4 - Automatic Meeting Preparation (NEW)
        "GET /api/preparation/briefings/upcoming",
        "GET /api/preparation/briefings/next",
        "GET /api/preparation/check",
        "POST /api/preparation/trigger",
    ]}