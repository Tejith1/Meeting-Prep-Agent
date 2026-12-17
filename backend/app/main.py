from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from app.core.config import settings
from app.db.base import engine, AsyncSessionLocal, init_db
from app.api import auth, contacts, meetings, memory, assistant, dashboard
import os

app = FastAPI(
    title="MeetMind API",
    description="AI-powered Personal Meeting Intelligence Agent",
    version="0.1.0",
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:3001", "*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register routers
app.include_router(auth.router)
app.include_router(contacts.router)
app.include_router(meetings.router)
app.include_router(memory.router)
app.include_router(assistant.router)

# Serve uploaded files
os.makedirs("uploads", exist_ok=True)
app.mount("/uploads", StaticFiles(directory="uploads"), name="uploads")


@app.on_event("startup")
async def startup():
    await init_db()


@app.get("/")
async def root():
    return {"message": "MeetMind API", "version": "0.1.0"}


@app.get("/health")
async def health_check():
    return {"status": "healthy"}


@app.get("/api/docs-test")
async def docs_test():
    return {"endpoints": [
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
    ]}