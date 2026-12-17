"""
Meeting Prep Agent - FastAPI Backend

Main application entry point. Integrates all phases.
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import uvicorn
import os

# Import route modules
from backend.commitment_routes import router as commitment_router
from backend.preparation_routes import router as preparation_router

app = FastAPI(
    title="Meeting Prep Agent API",
    version="0.1.0",
    description="""
    Intelligent meeting preparation agent that learns from past interactions
    and follows up on commitments.

    ## Phases
    - **Phase 1**: Foundation MVP (contacts, meetings, authentication)
    - **Phase 2**: Persistent memory & semantic search
    - **Phase 3**: Commitment intelligence - tracking promises and deadlines
    - **Phase 4**: Automatic meeting prep with calendar integration
    """
)

# CORS for frontend development
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure properly for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register routers
app.include_router(commitment_router)
app.include_router(preparation_router)

# Health check endpoint
@app.get("/health")
async def health_check():
    return {"status": "healthy", "phase": "3-commitment-intel"}


# Root endpoint
@app.get("/")
async def root():
    return {
        "message": "Meeting Prep Agent API",
        "version": "0.1.0",
        "phases": {
            "phase_1": "foundation-mvp (coming from friend)",
            "phase_2": "persistent-memory (coming from friend)",
            "phase_3": "commitment-intelligence (current)",
            "phase_4": "meeting-preparation (current)"
        },
        "endpoints": {
            "commitments": "/commitments",
            "health": "/health"
        }
    }


if __name__ == "__main__":
    uvicorn.run(
        "backend.main:app",
        host=os.environ.get("API_HOST", "0.0.0.0"),
        port=int(os.environ.get("API_PORT", 8000)),
        reload=True
    )