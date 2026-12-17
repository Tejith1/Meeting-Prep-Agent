"""
Phase 3: Database Repository

SQLAlchemy-based implementation of the CommitmentStorage interface.
"""

from datetime import date, datetime
from typing import List, Optional
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker, Session

from backend.commitment_service import CommitmentStorage
from backend.commitment_models import (
    Commitment, CommitmentStatus, CommitmentRole, CommitmentSource
)


class SQLAlchemyCommitmentStorage(CommitmentStorage):
    """Database-backed commitment storage."""

    def __init__(self, database_url: str):
        self.engine = create_engine(database_url)
        self.SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=self.engine)

    def _get_session(self) -> Session:
        return self.SessionLocal()

    def save_commitment(self, commitment: Commitment) -> Commitment:
        from backend.db.schemas import Commitment as DBCommitment, CommitmentSource as DBSource

        session = self._get_session()
        try:
            # Map to DB model
            db_commitment = DBCommitment(
                id=commitment.id,
                contact_id=commitment.contact_id,
                description=commitment.description,
                role=commitment.role,
                owner_is_me=commitment.owner_is_me,
                deadline=commitment.deadline,
                status=commitment.status,
                priority=commitment.priority,
                category=commitment.category,
                notes=commitment.notes,
                created_at=commitment.created_at or datetime.utcnow(),
                completed_at=commitment.completed_at,
                last_updated=commitment.last_updated or datetime.utcnow()
            )

            session.add(db_commitment)

            # Save source if exists
            if commitment.source:
                db_source = DBSource(
                    id=commitment.id + "-source",
                    commitment_id=commitment.id,
                    source_id=commitment.source.source_id,
                    source_type=commitment.source.source_type,
                    transcript_segment=commitment.source.transcript_segment,
                    confidence=commitment.source.confidence,
                    extracted_at=commitment.source.extracted_at or datetime.utcnow()
                )
                session.add(db_source)

            session.commit()
            return commitment

        except Exception as e:
            session.rollback()
            raise e
        finally:
            session.close()

    def get_commitment(self, commitment_id: str) -> Optional[Commitment]:
        from backend.db.schemas import Commitment as DBCommitment

        session = self._get_session()
        try:
            db_commitment = session.get(DBCommitment, commitment_id)
            if not db_commitment:
                return None

            return Commitment(
                id=db_commitment.id,
                contact_id=db_commitment.contact_id,
                description=db_commitment.description,
                role=db_commitment.role,
                owner_is_me=db_commitment.owner_is_me,
                deadline=db_commitment.deadline,
                status=db_commitment.status,
                priority=db_commitment.priority,
                category=db_commitment.category,
                notes=db_commitment.notes,
                created_at=db_commitment.created_at,
                completed_at=db_commitment.completed_at,
                source=CommitmentSource(
                    source_id='db',
                    source_type='db',
                    transcript_segment=None,
                    confidence=1.0
                ) if db_commitment.source_obj else None,
                related_commitment_ids=db_commitment.related_commitment_ids or []
            )
        finally:
            session.close()

    def find_commitments_by_contact(self, contact_id: str) -> List[Commitment]:
        from backend.db.schemas import Commitment as DBCommitment

        session = self._get_session()
        try:
            db_commitments = session.query(DBCommitment).filter(
                DBCommitment.contact_id == contact_id,
                DBCommitment.status == CommitmentStatus.ACTIVE
            ).all()

            return [
                Commitment(
                    id=c.id,
                    contact_id=c.contact_id,
                    description=c.description,
                    role=c.role,
                    owner_is_me=c.owner_is_me,
                    deadline=c.deadline,
                    status=c.status,
                    priority=c.priority,
                    category=c.category,
                    notes=c.notes,
                    created_at=c.created_at,
                    completed_at=c.completed_at
                )
                for c in db_commitments
            ]
        finally:
            session.close()

    def find_commitments_by_status(self, status: CommitmentStatus) -> List[Commitment]:
        from backend.db.schemas import Commitment as DBCommitment

        session = self._get_session()
        try:
            db_commitments = session.query(DBCommitment).filter(
                DBCommitment.status == status
            ).all()

            return [
                Commitment(
                    id=c.id,
                    contact_id=c.contact_id,
                    description=c.description,
                    role=c.role,
                    owner_is_me=c.owner_is_me,
                    deadline=c.deadline,
                    status=c.status,
                    priority=c.priority,
                    category=c.category,
                    notes=c.notes,
                    created_at=c.created_at,
                    completed_at=c.completed_at
                )
                for c in db_commitments
            ]
        finally:
            session.close()

    def update_commitment(self, commitment: Commitment) -> Commitment:
        from backend.db.schemas import Commitment as DBCommitment

        session = self._get_session()
        try:
            db_commitment = session.get(DBCommitment, commitment.id)
            if db_commitment:
                db_commitment.description = commitment.description
                db_commitment.role = commitment.role
                db_commitment.owner_is_me = commitment.owner_is_me
                db_commitment.deadline = commitment.deadline
                db_commitment.status = commitment.status
                db_commitment.priority = commitment.priority
                db_commitment.category = commitment.category
                db_commitment.notes = commitment.notes
                db_commitment.completed_at = commitment.completed_at
                db_commitment.last_updated = datetime.utcnow()
                session.commit()
            return commitment
        finally:
            session.close()

    def delete_commitment(self, commitment_id: str) -> bool:
        from backend.db.schemas import Commitment as DBCommitment

        session = self._get_session()
        try:
            commitment = session.get(DBCommitment, commitment_id)
            if commitment:
                session.delete(commitment)
                session.commit()
                return True
            return False
        finally:
            session.close()

    def find_overdue_commitments(self) -> List[Commitment]:
        from backend.db.schemas import Commitment as DBCommitment

        session = self._get_session()
        try:
            today = date.today()
            db_commitments = session.query(DBCommitment).filter(
                DBCommitment.status == CommitmentStatus.ACTIVE,
                DBCommitment.deadline < today
            ).all()

            return [
                Commitment(
                    id=c.id,
                    contact_id=c.contact_id,
                    description=c.description,
                    role=c.role,
                    owner_is_me=c.owner_is_me,
                    deadline=c.deadline,
                    status=c.status,
                    priority=c.priority,
                    category=c.category,
                    notes=c.notes,
                    created_at=c.created_at,
                    completed_at=c.completed_at
                )
                for c in db_commitments
            ]
        finally:
            session.close()

    def find_commitments_due_before(self, target_date: date) -> List[Commitment]:
        from backend.db.schemas import Commitment as DBCommitment

        session = self._get_session()
        try:
            db_commitments = session.query(DBCommitment).filter(
                DBCommitment.status == CommitmentStatus.ACTIVE,
                DBCommitment.deadline <= target_date
            ).all()

            return [
                Commitment(
                    id=c.id,
                    contact_id=c.contact_id,
                    description=c.description,
                    role=c.role,
                    owner_is_me=c.owner_is_me,
                    deadline=c.deadline,
                    status=c.status,
                    priority=c.priority,
                    category=c.category,
                    notes=c.notes,
                    created_at=c.created_at,
                    completed_at=c.completed_at
                )
                for c in db_commitments
            ]
        finally:
            session.close()