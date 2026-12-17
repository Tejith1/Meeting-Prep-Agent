"""
Phase 3: Tests for Commitment Service

Unit tests for commitment tracking functionality.
"""

import pytest
from datetime import date, timedelta, datetime
from backend.commitment_service import (
    CommitmentService, InMemoryCommitmentStorage,
    PatternBasedExtractor, get_commitment_service
)
from backend.commitment_models import (
    Commitment, CommitmentRole, CommitmentStatus,
    CommitmentSource
)


class TestCommitmentExtraction:
    """Tests for commitment extraction from transcripts."""

    @pytest.fixture
    def service(self):
        storage = InMemoryCommitmentStorage()
        return CommitmentService(storage)

    @pytest.fixture
    def sample_transcript(self):
        return """
        Meeting with John Smith - 2024-01-15

        John said he will send over the project proposal by Friday.
        I need to review the budget allocation details.
        You should schedule a follow-up meeting for next week.
        I'll get back to you on the timeline after checking with legal.
        Please provide the Q3 data by Thursday.
        """

    def test_extract_basic_commitments(self, service, sample_transcript):
        commitments = service.process_transcript(
            sample_transcript,
            contact_id="contact-123",
            meeting_id="meeting-456"
        )

        assert len(commitments) > 0
        for c in commitments:
            assert c.contact_id == "contact-123"
            assert c.status == CommitmentStatus.ACTIVE

    def test_commitment_has_required_fields(self, service, sample_transcript):
        """Verify extracted commitments have all required fields."""
        commitments = service.process_transcript(
            sample_transcript,
            contact_id="contact-123"
        )

        for c in commitments:
            assert c.id is not None
            assert c.description is not None
            assert c.created_at is not None


class TestCommitmentLifecycle:
    """Tests for commitment status transitions."""

    @pytest.fixture
    def service(self):
        storage = InMemoryCommitmentStorage()
        return CommitmentService(storage)

    @pytest.fixture
    def sample_commitment(self):
        return Commitment(
            id="test-commit-1",
            contact_id="contact-123",
            description="Review the budget",
            role=CommitmentRole.PROACTIVE,
            owner_is_me=True,
            deadline=date.today() + timedelta(days=3),
            status=CommitmentStatus.ACTIVE,
            source=CommitmentSource(
                source_id="meeting-1",
                source_type="meeting",
                transcript_segment="Sample",
                confidence=0.9
            )
        )

    def test_mark_completed(self, service, sample_commitment):
        service.storage.save_commitment(sample_commitment)
        result = service.mark_completed(sample_commitment.id)

        assert result is True
        updated = service.storage.get_commitment(sample_commitment.id)
        assert updated.status == CommitmentStatus.COMPLETED
        assert updated.completed_at is not None

    def test_mark_cancelled(self, service, sample_commitment):
        service.storage.save_commitment(sample_commitment)
        result = service.mark_cancelled(
            sample_commitment.id,
            reason="Project cancelled"
        )

        assert result is True
        updated = service.storage.get_commitment(sample_commitment.id)
        assert updated.status == CommitmentStatus.CANCELLED

    def test_update_deadline(self, service, sample_commitment):
        service.storage.save_commitment(sample_commitment)
        new_date = date.today() + timedelta(days=14)

        result = service.update_deadline(sample_commitment.id, new_date)
        assert result is True

        updated = service.storage.get_commitment(sample_commitment.id)
        assert updated.deadline == new_date

    def test_cannot_complete_nonexistent_commitment(self, service):
        result = service.mark_completed("nonexistent-id")
        assert result is False

    def test_cannot_cancel_nonexistent_commitment(self, service):
        result = service.mark_cancelled("nonexistent-id")
        assert result is False


class TestCommitmentMonitor:
    """Tests for commitment monitoring and aggregation."""

    @pytest.fixture
    def service(self):
        return CommitmentService(InMemoryCommitmentStorage())

    def test_get_monitor(self, service):
        today = date.today()

        # Active commitment due in 2 days for contact 1
        service.storage.save_commitment(Commitment(
            id="active-1",
            contact_id="contact-1",
            description="Active task",
            role=CommitmentRole.PROACTIVE,
            owner_is_me=True,
            deadline=today + timedelta(days=2),
            status=CommitmentStatus.ACTIVE,
            source=CommitmentSource(
                source_id="m1",
                source_type="meeting",
                confidence=0.9
            )
        ))

        # Overdue commitment
        service.storage.save_commitment(Commitment(
            id="overdue-1",
            contact_id="contact-2",
            description="Overdue task",
            role=CommitmentRole.REACTIVE,
            owner_is_me=False,
            deadline=today - timedelta(days=1),
            status=CommitmentStatus.ACTIVE,
            source=CommitmentSource(
                source_id="m2",
                source_type="meeting",
                confidence=0.9
            )
        ))

        # Completed commitment
        completed = Commitment(
            id="completed-1",
            contact_id="contact-1",
            description="Completed task",
            role=CommitmentRole.PROACTIVE,
            owner_is_me=True,
            status=CommitmentStatus.COMPLETED,
            source=CommitmentSource(
                source_id="m3",
                source_type="meeting",
                confidence=0.9
            )
        )
        completed.completed_at = datetime.now() - timedelta(days=2)
        service.storage.save_commitment(completed)

        monitor = service.get_monitor("contact-1")

        assert monitor is not None
        assert monitor.contact_id == "contact-1"
        assert isinstance(monitor.summary, dict)


class TestPatternExtractor:
    """Tests for the pattern-based commitment extractor."""

    @pytest.fixture
    def extractor(self):
        return PatternBasedExtractor()

    def test_extracts_proactive_commitments(self, extractor):
        text = "I need to send the report by Friday."
        results = extractor.extract_from_text(text, "contact-1")
        assert len(results) > 0

    def test_extracts_reactive_commitments(self, extractor):
        text = "You should schedule a meeting."
        results = extractor.extract_from_text(text, "contact-1")
        assert len(results) > 0