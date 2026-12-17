"""
Phase 3: Database Migrations

Migrations for commitment tracking tables.
Run with: python -m backend.db.migrations
"""

from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
import os

# Database URL from environment
DATABASE_URL = os.environ.get(
    'DATABASE_URL',
    'postgresql+psycopg2://user:password@localhost:5432/meeting_prep'
)

engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


MIGRATION_001_COMMITMENTS = """
-- Create commitment status enum type
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'commitmentstatus') THEN
        CREATE TYPE commitmentstatus AS ENUM ('active', 'completed', 'cancelled', 'missed', 'changed');
    END IF;
END $$;

-- Create commitment role enum type
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'commitmentrole') THEN
        CREATE TYPE commitmentrole AS ENUM ('proactive', 'reactive', 'acknowledgment');
    END IF;
END $$;

-- Create commitments table
CREATE TABLE IF NOT EXISTS commitments (
    id VARCHAR(36) PRIMARY KEY DEFAULT gen_random_uuid()::text,
    contact_id VARCHAR(36) NOT NULL REFERENCES contacts(id) ON DELETE CASCADE,
    description TEXT NOT NULL,
    role commitmentrole NOT NULL DEFAULT 'proactive',
    owner_is_me BOOLEAN NOT NULL DEFAULT TRUE,
    deadline DATE,
    status commitmentstatus NOT NULL DEFAULT 'active',
    priority INTEGER NOT NULL DEFAULT 3,
    category VARCHAR(100),
    notes TEXT,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    completed_at TIMESTAMP WITH TIME ZONE,
    last_updated TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Create commitment_sources table
CREATE TABLE IF NOT EXISTS commitment_sources (
    id VARCHAR(36) PRIMARY KEY DEFAULT gen_random_uuid()::text,
    commitment_id VARCHAR(36) NOT NULL REFERENCES commitments(id) ON DELETE CASCADE,
    source_id VARCHAR(255) NOT NULL,
    source_type VARCHAR(50) NOT NULL,
    transcript_segment TEXT,
    confidence FLOAT DEFAULT 1.0,
    extracted_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Create commitment_changes table
CREATE TABLE IF NOT EXISTS commitment_changes (
    id VARCHAR(36) PRIMARY KEY DEFAULT gen_random_uuid()::text,
    original_commitment_id VARCHAR(36) NOT NULL REFERENCES commitments(id) ON DELETE CASCADE,
    change_type VARCHAR(50) NOT NULL,
    previous_value JSONB,
    new_value JSONB,
    changed_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    changed_by VARCHAR(36) NOT NULL
);

-- Create commitment_notifications table
CREATE TABLE IF NOT EXISTS commitment_notifications (
    id VARCHAR(36) PRIMARY KEY DEFAULT gen_random_uuid()::text,
    commitment_id VARCHAR(36) NOT NULL REFERENCES commitments(id) ON DELETE CASCADE,
    notification_type VARCHAR(50) NOT NULL,
    message TEXT NOT NULL,
    sent_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    channel VARCHAR(20) DEFAULT 'email'
);

-- Create indices for performance
CREATE INDEX IF NOT EXISTS idx_commitments_contact_id ON commitments(contact_id);
CREATE INDEX IF NOT EXISTS idx_commitments_status ON commitments(status);
CREATE INDEX IF NOT EXISTS idx_commitments_deadline ON commitments(deadline) WHERE deadline IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_commitments_owner_is_me ON commitments(owner_is_me);
CREATE INDEX IF NOT EXISTS idx_commitment_sources_commitment_id ON commitment_sources(commitment_id);
CREATE INDEX IF NOT EXISTS idx_commitment_changes_original ON commitment_changes(original_commitment_id);
CREATE INDEX IF NOT EXISTS idx_commitment_notifications_commitment_id ON commitment_notifications(commitment_id);
"""


MIGRATION_002_PGVECTOR = """
-- Enable pgvector extension
CREATE EXTENSION IF NOT EXISTS vector;

-- Add embedding column to commitment_sources for semantic search
ALTER TABLE IF EXISTS commitment_sources ADD COLUMN IF NOT EXISTS embedding vector(768);

-- Create index on embeddings for similarity search
CREATE INDEX IF NOT EXISTS idx_commitment_sources_embedding ON commitment_sources USING hnsw (embedding vector_l2_ops);
"""


def run_migrations():
    """Run all migrations."""
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    session = SessionLocal()

    try:
        print("Running Phase 3 migrations...")

        # Migration 001: Commitments tables
        print("  - Creating commitment status and role types...")
        session.execute(text(MIGRATION_001_COMMITMENTS))

        # Migration 002: pgvector support
        print("  - Adding pgvector extension and embedding support...")
        session.execute(text(MIGRATION_002_PGVECTOR))

        session.commit()
        print("✓ Phase 3 migrations completed successfully")
        return True

    except Exception as e:
        session.rollback()
        print(f"✗ Migration failed: {e}")
        return False
    finally:
        session.close()


if __name__ == "__main__":
    success = run_migrations()
    exit(0 if success else 1)