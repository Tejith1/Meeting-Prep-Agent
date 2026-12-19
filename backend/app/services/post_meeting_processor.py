"""
Phase 5: Post-Meeting Processing Pipeline

End-to-end pipeline for processing meetings after they end:
Audio/Transcript Ingestion → Text Extraction → Speaker Identification →
Meeting Analysis → Decision Extraction → Commitment Extraction →
Action Item Assignment → Historical Commitment Comparison → User Verification →
Memory Update → Follow-up Draft Generation

All stages are idempotent and track processing status.
"""

import os
import json
import uuid
from datetime import datetime
from typing import List, Optional, Dict, Any, Tuple
from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, or_, func
from app.db.base import get_db

from app.models.models import (
    Meeting, Transcript, MeetingSummary, MemoryChunk, Contact,
    MeetingParticipant, User, Decision, ActionItem, Commitment,
    CommitmentEvent, FollowUpDraft, MeetingProcessingJob
)
from app.services.transcript_processor import transcript_processor
from app.services.gemini_service import gemini_service
from app.services.memory_service import MemoryService
from app.services.retrieval_service import RetrievalService
from app.services.task_utils import (
    encode_task_meta,
    normalize_category,
    normalize_task_type,
    DEFAULT_MINUTES_BY_TYPE,
)
from app.services.notification_hub import notify_task_assigned
from app.core.config import settings
import logging

logger = logging.getLogger(__name__)

# In-memory cache of latest stage breakdown per meeting_id for UI process visualization
_STAGE_RESULTS_CACHE: Dict[str, Dict[str, Any]] = {}


def get_cached_stages(meeting_id: str) -> Dict[str, Any]:
    return _STAGE_RESULTS_CACHE.get(str(meeting_id), {})


class ProcessingStatus:
    UPLOADED = "uploaded"
    PROCESSING = "processing"
    AWAITING_REVIEW = "awaiting_review"
    COMPLETED = "completed"
    FAILED = "failed"


class PostMeetingProcessor:
    """
    Orchestrates the complete post-meeting processing pipeline.
    All operations are idempotent - retrying does not create duplicates.
    """

    def __init__(self, db: AsyncSession):
        self.db = db
        self.memory_service = MemoryService(db)
        self.retrieval = RetrievalService(db)

    async def start_processing(
        self,
        meeting_id: uuid.UUID,
        user_id: uuid.UUID,
        job_type: str = "full_pipeline"
    ) -> str:
        """
        Start or resume processing for a meeting.
        Returns the job ID. Idempotent - returns existing job if in progress.
        """
        # Check for existing pending/processing job
        existing = await self.db.execute(
            select(MeetingProcessingJob).where(
                and_(
                    MeetingProcessingJob.meeting_id == meeting_id,
                    MeetingProcessingJob.user_id == user_id,
                    MeetingProcessingJob.status.in_([
                        ProcessingStatus.UPLOADED,
                        ProcessingStatus.PROCESSING,
                        ProcessingStatus.AWAITING_REVIEW,
                    ])
                )
            )
        )
        existing_job = existing.scalar_one_or_none()

        if existing_job:
            return str(existing_job.id)

        # Create new job
        job = MeetingProcessingJob(
            id=uuid.uuid4(),
            user_id=user_id,
            meeting_id=meeting_id,
            job_type=job_type,
            status=ProcessingStatus.UPLOADED,
        )
        self.db.add(job)
        await self.db.flush()

        # Update meeting status
        meeting = await self.db.get(Meeting, meeting_id)
        if meeting:
            meeting.status = "processing"

        await self.db.commit()
        return str(job.id)

    async def run_pipeline(self, job_id: uuid.UUID) -> Dict[str, Any]:
        """
        Execute the full post-meeting processing pipeline.
        Idempotent - safe to retry.
        """
        job = await self.db.get(MeetingProcessingJob, job_id)
        if not job:
            raise ValueError(f"Processing job {job_id} not found")

        meeting = await self.db.get(Meeting, job.meeting_id)
        if not meeting:
            raise ValueError(f"Meeting {job.meeting_id} not found")

        results: Dict[str, Any] = {
            "job_id": str(job_id),
            "meeting_id": str(meeting.id),
            "stages": {},
        }

        try:
            # Stage 1: Text Extraction / Transcription
            job.status = ProcessingStatus.PROCESSING
            await self.db.commit()

            transcript = await self._get_or_create_transcript(meeting, job.user_id)
            results["stages"]["transcript"] = {
                "status": transcript.status,
                "text_length": len(transcript.raw_text) if transcript.raw_text else 0,
            }

            # Stage 2: Speaker and Contact Identification
            participants = await self._identify_participants(meeting, transcript)
            results["stages"]["participants"] = {
                "count": len(participants),
                "identified": [p["contact_name"] for p in participants if p.get("contact_name")],
            }

            # Stage 3: Meeting Analysis (Structured Extraction & 3-Way Task Classification)
            analysis = await self._analyze_meeting(meeting, transcript, participants)
            results["stages"]["analysis"] = {
                "overview": analysis.get("overview", ""),
                "topics_count": len(analysis.get("topics", [])),
                "decisions_found": len(analysis.get("decisions", [])),
                "action_items_found": (
                    len(analysis.get("action_items", []))
                    + len(analysis.get("discussed_tasks", []))
                    + len(analysis.get("milestones", []))
                ),
                "assigned_tasks_found": len(analysis.get("action_items", [])),
                "discussed_tasks_found": len(analysis.get("discussed_tasks", [])),
                "milestones_found": len(analysis.get("milestones", [])),
                "commitments_found": len(analysis.get("commitments", [])),
                **({"error": analysis["error"]} if analysis.get("error") else {}),
            }

            # Stage 4: Decision Extraction
            decisions = await self._extract_decisions(meeting, job.user_id, analysis)
            results["stages"]["decisions"] = {
                "count": len(decisions),
                "ids": [str(d.id) for d in decisions],
            }

            # Stage 5: Commitment Extraction
            commitments = await self._extract_commitments(meeting, job.user_id, analysis, participants)
            results["stages"]["commitments"] = {
                "count": len(commitments),
                "new": sum(1 for c in commitments if c.get("is_new")),
                "updated": sum(1 for c in commitments if c.get("is_updated")),
            }

            # Stage 6: Action Item Classification (Assigned Tasks, Discussed Tasks, Milestones) & Assignment
            action_items, item_breakdown = await self._extract_action_items(
                meeting, job.user_id, analysis, commitments, participants
            )
            results["stages"]["action_items"] = {
                "count": len(action_items),
                "assigned": sum(1 for ai in action_items if ai.owner_id),
                "assigned_tasks": item_breakdown["assigned"],
                "discussed_tasks": item_breakdown["discussed"],
                "milestones": item_breakdown["milestone"],
                "categories": item_breakdown["categories"],
                "ids": [str(ai.id) for ai in action_items],
            }

            # Stage 7: Historical Commitment Comparison
            comparison = await self._compare_with_history(meeting, job.user_id, commitments)
            results["stages"]["comparison"] = comparison

            # Stage 8: Memory Update (non-fatal)
            try:
                memory_result = await self._update_memory(meeting, job.user_id, analysis, commitments)
            except Exception as mem_err:
                logger.warning(f"Memory stage failed for meeting {meeting.id}: {mem_err}")
                memory_result = {"chunks_created": 0, "embeddings_created": 0, "error": str(mem_err)}
            results["stages"]["memory"] = memory_result

            # Stage 9: Follow-up Draft Generation (non-fatal)
            try:
                followup = await self._generate_followup_draft(meeting, job.user_id, analysis, commitments)
                results["stages"]["followup"] = {
                    "created": followup is not None,
                    "draft_id": str(followup.id) if followup else None,
                }
            except Exception as f_err:
                logger.warning(f"Follow-up draft stage failed for meeting {meeting.id}: {f_err}")
                results["stages"]["followup"] = {"created": False, "error": str(f_err)}

            # Mark complete
            job.status = ProcessingStatus.AWAITING_REVIEW
            meeting.status = "completed"
            job.completed_at = datetime.utcnow()
            await self.db.commit()

            results["overall_status"] = ProcessingStatus.AWAITING_REVIEW
            _STAGE_RESULTS_CACHE[str(meeting.id)] = results["stages"]
            return results

        except Exception as e:
            job.status = ProcessingStatus.FAILED
            job.error_message = str(e)
            meeting.status = "failed"
            await self.db.commit()
            results["overall_status"] = ProcessingStatus.FAILED
            results["error"] = str(e)
            raise

    # ── Stage implementations ──

    async def _get_or_create_transcript(
        self, meeting: Meeting, user_id: uuid.UUID
    ) -> Transcript:
        """Get existing transcript or create placeholder if none exists."""
        result = await self.db.execute(
            select(Transcript).where(Transcript.meeting_id == meeting.id)
        )
        transcript = result.scalar_one_or_none()

        if transcript and transcript.raw_text:
            return transcript

        # No transcript yet - create a pending one
        if not transcript:
            transcript = Transcript(
                id=uuid.uuid4(),
                meeting_id=meeting.id,
                user_id=user_id,
                filename="pending",
                file_type="text/plain",
                status="uploaded",
            )
            self.db.add(transcript)
            await self.db.flush()

        return transcript

    async def _identify_participants(
        self, meeting: Meeting, transcript: Transcript
    ) -> List[Dict[str, Any]]:
        """Identify speakers and match them to known contacts."""
        participants = []
        result = await self.db.execute(
            select(MeetingParticipant).where(MeetingParticipant.meeting_id == meeting.id)
        )
        for mp in result.scalars().all():
            contact = await self.db.get(Contact, mp.contact_id)
            participants.append({
                "participant_id": str(mp.id),
                "contact_id": str(mp.contact_id),
                "contact_name": contact.full_name if contact else None,
                "role": mp.role,
            })
        return participants

    async def _analyze_meeting(
        self,
        meeting: Meeting,
        transcript: Transcript,
        participants: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        """Use Gemini to extract structured meeting intelligence and classify tasks."""
        if not transcript.raw_text:
            return {
                "overview": "",
                "topics": [],
                "decisions": [],
                "action_items": [],
                "commitments": [],
                "unresolved_questions": [],
                "risks": [],
                "next_steps": [],
            }

        # Include known contacts so Gemini can match owners accurately
        contact_names = []
        if participants:
            contact_names = [p["contact_name"] for p in participants if p.get("contact_name")]
        known_contacts_str = ", ".join(contact_names) if contact_names else "None specified"

        prompt = f"""You are an expert meeting intelligence analyst, task classifier, and schedule planner.
Analyze the following meeting/call transcript (even if it comes from live speech recognition with minor transcription errors) and classify ALL actionable items into THREE explicit buckets:
1. "action_items" (assigned tasks): tasks explicitly assigned to or committed by a person.
2. "discussed_tasks": tasks, ideas, follow-ups, or work items that were talked about or needed, even if no owner was finalized yet.
3. "milestones": key deliverables, deadlines, demos, launches, releases, checkpoints, or major project goals.

MEETING TITLE: {meeting.title}
MEETING DATE: {meeting.meeting_date.isoformat() if meeting.meeting_date else 'unknown'}
DESCRIPTION: {meeting.description or 'none'}
KNOWN PARTICIPANTS: {known_contacts_str}

TRANSCRIPT:
{transcript.raw_text}

Return ONLY valid JSON with this exact structure:
{{
  "overview": "1-2 sentence high-level summary",
  "topics": [
    {{"title": "Topic name", "description": "What was discussed", "confidence": 0.9}}
  ],
  "decisions": [
    {{"description": "Specific decision made", "confidence": 0.9, "source_excerpt": "relevant transcript text"}}
  ],
  "action_items": [
    {{
      "description": "Clear, actionable assigned task",
      "task_type": "assigned",
      "category": "engineering|follow_up|client_comms|research|review|design|scheduling|documentation|decision_needed|other",
      "owner": "Exact person name responsible (or null if unclear)",
      "deadline": "YYYY-MM-DD or null (resolve relative dates against MEETING DATE)",
      "priority": 2,
      "estimated_minutes": 45,
      "confidence": 0.9,
      "source_excerpt": "Short verbatim quote from transcript"
    }}
  ],
  "discussed_tasks": [
    {{
      "description": "Task or next step discussed during the meeting",
      "task_type": "discussed",
      "category": "engineering|follow_up|client_comms|research|review|design|scheduling|documentation|decision_needed|other",
      "owner": "Person mentioned (or null)",
      "deadline": "YYYY-MM-DD or null",
      "priority": 3,
      "estimated_minutes": 30,
      "confidence": 0.75,
      "source_excerpt": "Short verbatim quote from transcript"
    }}
  ],
  "milestones": [
    {{
      "description": "Major deliverable, launch, demo, checkpoint, or goal",
      "task_type": "milestone",
      "category": "engineering|follow_up|client_comms|research|review|design|scheduling|documentation|decision_needed|other",
      "owner": "Lead person responsible (or null)",
      "deadline": "YYYY-MM-DD or null",
      "priority": 1,
      "estimated_minutes": 60,
      "confidence": 0.85,
      "source_excerpt": "Short verbatim quote from transcript"
    }}
  ],
  "commitments": [
    {{
      "description": "What was committed",
      "category": "engineering|follow_up|client_comms|research|review|design|scheduling|documentation|decision_needed|other",
      "owner": "Person making commitment (or null)",
      "deadline": "YYYY-MM-DD or null",
      "type": "proactive|reactive|acknowledgment",
      "confidence": 0.9,
      "source_excerpt": "relevant transcript text"
    }}
  ],
  "unresolved_questions": ["Question text"],
  "risks": ["Risk description"],
  "next_steps": ["Suggested next step"]
}}

RULES:
- Capture EVERY assigned task, discussed task, and milestone present in the transcript
- If a transcript is short or imperfect, still extract any plausible discussed task or milestone clearly grounded in the text
- Never invent people or fake facts not present in the transcript
- Resolve relative dates ("today", "tomorrow", "friday", "next week", "end of day") relative to MEETING DATE
- Priority: 1 = critical/urgent, 2 = high, 3 = medium, 4 = low, 5 = nice-to-have
- Match owner names to KNOWN PARTICIPANTS whenever possible
- Return empty arrays when truly nothing matches"""

        try:
            data = await gemini_service.generate_json(prompt, temperature=0.2)
            # Ensure all 3 keys exist
            data.setdefault("action_items", [])
            data.setdefault("discussed_tasks", [])
            data.setdefault("milestones", [])
            return data
        except Exception as e:
            logger.error(f"Meeting analysis failed, using heuristic fallback: {e}")
            return self._heuristic_classify_transcript(transcript.raw_text, str(e))

    def _heuristic_classify_transcript(self, raw_text: str, error_msg: str = "") -> Dict[str, Any]:
        """Deterministic fallback classifier so assigned, discussed, and milestone items are still extracted if AI fails."""
        import re
        assigned: List[Dict[str, Any]] = []
        discussed: List[Dict[str, Any]] = []
        milestones: List[Dict[str, Any]] = []

        for raw_line in (raw_text or "").splitlines():
            line = raw_line.strip()
            if len(line) < 8:
                continue
            low = line.lower()
            clean = re.sub(r"^speaker\s*\d+\s*:\s*", "", line, flags=re.I).strip()
            if any(k in low for k in ("milestone", "launch", "release", "demo", "deadline", "deliverable", "go live", "ship by", "phase ")):
                milestones.append({
                    "description": clean[:200],
                    "task_type": "milestone",
                    "category": "engineering" if any(w in low for w in ("ship", "release", "deploy", "build", "api")) else "scheduling",
                    "owner": None,
                    "deadline": None,
                    "priority": 1,
                    "estimated_minutes": 60,
                    "source_excerpt": clean[:160],
                })
            elif any(k in low for k in ("i will ", "i'll ", "assign ", "take care of", "responsible for", "will handle", "will send", "will update", "will do")):
                assigned.append({
                    "description": clean[:200],
                    "task_type": "assigned",
                    "category": "follow_up",
                    "owner": None,
                    "deadline": None,
                    "priority": 2,
                    "estimated_minutes": 45,
                    "source_excerpt": clean[:160],
                })
            elif any(k in low for k in ("need to", "should ", "we could", "let's ", "todo", "to-do", "task", "follow up", "check ", "review ", "update ")):
                discussed.append({
                    "description": clean[:200],
                    "task_type": "discussed",
                    "category": "follow_up",
                    "owner": None,
                    "deadline": None,
                    "priority": 3,
                    "estimated_minutes": 30,
                    "source_excerpt": clean[:160],
                })

        return {
            "overview": "Extracted via fallback classifier.",
            "topics": [],
            "decisions": [],
            "action_items": assigned,
            "discussed_tasks": discussed,
            "milestones": milestones,
            "commitments": [],
            "unresolved_questions": [],
            "risks": [],
            "next_steps": [],
            "error": error_msg,
        }

    async def _extract_decisions(
        self, meeting: Meeting, user_id: uuid.UUID, analysis: Dict[str, Any]
    ) -> List:
        """Extract and save decisions from analysis."""
        from app.models.models import Decision

        decisions = []
        for d in analysis.get("decisions", []):
            # Check for duplicate (same meeting + similar description)
            existing = await self.db.execute(
                select(Decision).where(
                    and_(
                        Decision.meeting_id == meeting.id,
                        Decision.description == d.get("description", ""),
                    )
                )
            )
            if existing.scalar_one_or_none():
                continue

            decision = Decision(
                id=uuid.uuid4(),
                user_id=user_id,
                meeting_id=meeting.id,
                description=d.get("description", ""),
                source_reference=d.get("source_excerpt"),
                confidence=float(d.get("confidence", 0.5)),
                review_status="pending",
            )
            self.db.add(decision)
            decisions.append(decision)

        await self.db.flush()
        return decisions

    async def _extract_commitments(
        self,
        meeting: Meeting,
        user_id: uuid.UUID,
        analysis: Dict[str, Any],
        participants: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        """Extract commitments and compare with history."""
        from app.models.models import Commitment, CommitmentEvent

        results = []
        contact_map = {p["contact_name"]: p["contact_id"] for p in participants if p.get("contact_name")}

        for c in analysis.get("commitments", []):
            description = c.get("description", "")
            if not description:
                continue

            owner_name = c.get("owner")
            owner_id = contact_map.get(owner_name) if owner_name else None

            # Check for existing similar commitment (idempotent)
            existing = await self.db.execute(
                select(Commitment).where(
                    and_(
                        Commitment.user_id == user_id,
                        Commitment.description == description,
                        Commitment.status == "active",
                    )
                ).order_by(Commitment.created_at.desc())
            )
            existing_commitment = existing.scalar_one_or_none()

            is_new = True
            is_updated = False

            if existing_commitment:
                # Compare with historical commitment
                is_new = False
                old_deadline = existing_commitment.deadline
                new_deadline = self._parse_deadline(c.get("deadline"))

                if new_deadline and new_deadline != old_deadline:
                    is_updated = True
                    # Record change event
                    event = CommitmentEvent(
                        id=uuid.uuid4(),
                        commitment_id=str(existing_commitment.id),
                        event_type="deadline_changed",
                        previous_value={"deadline": str(old_deadline) if old_deadline else None},
                        new_value={"deadline": str(new_deadline) if new_deadline else None},
                        source_meeting_id=meeting.id,
                        source_reference=c.get("source_excerpt"),
                    )
                    self.db.add(event)

                    existing_commitment.deadline = new_deadline
                    existing_commitment.updated_at = datetime.utcnow()
                elif c.get("deadline") and not old_deadline:
                    is_updated = True
                    existing_commitment.deadline = new_deadline
                    existing_commitment.updated_at = datetime.utcnow()
            else:
                # Create new commitment
                commitment = Commitment(
                    id=uuid.uuid4(),
                    user_id=user_id,
                    contact_id=owner_id,
                    meeting_id=meeting.id,
                    description=description,
                    status="active",
                    deadline=self._parse_deadline(c.get("deadline")),
                    owner_id=owner_id,
                    category=normalize_category(c.get("category")),
                    confidence=float(c.get("confidence", 0.5)),
                    source_reference=c.get("source_excerpt"),
                )
                self.db.add(commitment)
                await self.db.flush()
                results.append({
                    "commitment_id": str(commitment.id),
                    "description": description,
                    "owner": owner_name,
                    "owner_id": str(owner_id) if owner_id else None,
                    "deadline": c.get("deadline"),
                    "is_new": is_new,
                    "is_updated": is_updated,
                })
                continue

            results.append({
                "commitment_id": str(existing_commitment.id),
                "description": description,
                "owner": owner_name,
                "owner_id": str(owner_id) if owner_id else None,
                "deadline": c.get("deadline"),
                "is_new": is_new,
                "is_updated": is_updated,
            })

        await self.db.flush()
        return results

    async def _extract_action_items(
        self,
        meeting: Meeting,
        user_id: uuid.UUID,
        analysis: Dict[str, Any],
        commitments: List[Dict[str, Any]],
        participants: Optional[List[Dict[str, Any]]] = None,
    ) -> Tuple[List, Dict[str, Any]]:
        """Extract, classify (assigned / discussed / milestone), and assign action items from analysis."""
        from app.models.models import ActionItem

        all_contacts_res = await self.db.execute(
            select(Contact).where(Contact.user_id == user_id)
        )
        all_contacts = all_contacts_res.scalars().all()

        def _match_contact(name: Optional[str]) -> Optional[Contact]:
            if not name:
                return None
            needle = name.strip().lower()
            for c in all_contacts:
                if c.full_name and needle == c.full_name.strip().lower():
                    return c
            for c in all_contacts:
                if c.full_name and (needle in c.full_name.strip().lower() or c.full_name.strip().lower() in needle):
                    return c
            return None

        default_contact_id = None
        if participants and len(participants) == 1 and participants[0].get("contact_id"):
            default_contact_id = participants[0]["contact_id"]

        combined: List[Tuple[Dict[str, Any], str]] = []
        for ai in analysis.get("action_items", []) or []:
            combined.append((ai, "assigned"))
        for dt in analysis.get("discussed_tasks", []) or []:
            combined.append((dt, "discussed"))
        for ms in analysis.get("milestones", []) or []:
            combined.append((ms, "milestone"))

        action_items = []
        breakdown: Dict[str, Any] = {
            "assigned": 0,
            "discussed": 0,
            "milestone": 0,
            "categories": {},
        }
        seen_descriptions = set()

        for ai, default_type in combined:
            description = (ai.get("description") or "").strip()
            if not description:
                continue
            desc_key = description.lower()
            if desc_key in seen_descriptions:
                continue
            seen_descriptions.add(desc_key)

            existing = await self.db.execute(
                select(ActionItem).where(
                    and_(
                        ActionItem.meeting_id == meeting.id,
                        ActionItem.description == description,
                    )
                )
            )
            if existing.scalar_one_or_none():
                continue

            owner_name = ai.get("owner")
            matched_contact = _match_contact(owner_name)
            owner_id = matched_contact.id if matched_contact else None
            contact_id = owner_id or (uuid.UUID(default_contact_id) if default_contact_id else None)

            t_type = normalize_task_type(ai.get("task_type") or default_type, has_owner=bool(owner_id or owner_name))
            cat = normalize_category(ai.get("category"))
            est_min = ai.get("estimated_minutes") or DEFAULT_MINUTES_BY_TYPE.get(t_type, 30)
            deadline = self._parse_deadline(ai.get("deadline"))

            commitment_id = None
            for c in commitments:
                if c["description"].lower() == desc_key:
                    commitment_id = c.get("commitment_id")
                    break

            try:
                priority = max(1, min(5, int(ai.get("priority", 1 if t_type == "milestone" else (2 if t_type == "assigned" else 3)))))
            except (TypeError, ValueError):
                priority = 3

            meta = encode_task_meta(
                category=cat,
                excerpt=ai.get("source_excerpt"),
                owner_name=(matched_contact.full_name if matched_contact else owner_name),
                task_type=t_type,
                estimated_minutes=est_min,
                scheduled_date=deadline.date().isoformat() if deadline else None,
            )

            action_item = ActionItem(
                id=uuid.uuid4(),
                user_id=user_id,
                meeting_id=meeting.id,
                contact_id=contact_id,
                commitment_id=uuid.UUID(commitment_id) if commitment_id else None,
                description=description,
                owner_id=owner_id,
                deadline=deadline,
                priority=priority,
                status="pending",
                source_reference=meta,
            )
            self.db.add(action_item)
            action_items.append(action_item)
            breakdown[t_type] = breakdown.get(t_type, 0) + 1
            breakdown["categories"][cat] = breakdown["categories"].get(cat, 0) + 1

            if matched_contact:
                try:
                    await notify_task_assigned(
                        self.db,
                        task_description=description,
                        meeting=meeting,
                        assigner_user_id=str(user_id),
                        contact=matched_contact,
                        category=cat,
                        deadline=action_item.deadline,
                    )
                except Exception as n_err:
                    logger.warning(f"Task notification failed: {n_err}")

        await self.db.flush()
        return action_items, breakdown

    async def _compare_with_history(
        self, meeting: Meeting, user_id: uuid.UUID, commitments: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """Compare new commitments against historical ones."""
        # Get all active commitments for this user (excluding current meeting)
        result = await self.db.execute(
            select(Commitment).where(
                and_(
                    Commitment.user_id == user_id,
                    Commitment.status == "active",
                    Commitment.meeting_id != meeting.id,
                )
            )
        )
        historical = result.scalars().all()

        comparison = {
            "new_commitments": 0,
            "updated_commitments": 0,
            "completed_commitments": 0,
            "pending_commitments": 0,
            "contradictions": [],
            "superseded": [],
        }

        for c in commitments:
            if c.get("is_new"):
                comparison["new_commitments"] += 1
            if c.get("is_updated"):
                comparison["updated_commitments"] += 1

        # Find pending commitments (active, past deadline or no recent activity)
        now = datetime.utcnow()
        for h in historical:
            if h.deadline and h.deadline < now:
                comparison["pending_commitments"] += 1

        return comparison

    async def _update_memory(
        self,
        meeting: Meeting,
        user_id: uuid.UUID,
        analysis: Dict[str, Any],
        commitments: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """Update relationship memory (awaiting user review)."""
        # Get or create meeting summary
        result = await self.db.execute(
            select(MeetingSummary).where(MeetingSummary.meeting_id == meeting.id)
        )
        summary = result.scalar_one_or_none()

        if not summary:
            summary = MeetingSummary(
                id=uuid.uuid4(),
                meeting_id=meeting.id,
                user_id=meeting.user_id,
                overview=analysis.get("overview"),
                detailed_summary=analysis.get("overview"),
                topics=analysis.get("topics", []),
                decisions=[d.get("description", "") for d in analysis.get("decisions", [])],
                unresolved_questions=analysis.get("unresolved_questions", []),
                key_takeaways=analysis.get("next_steps", []),
                participants_mentioned=[],
            )
            self.db.add(summary)
            await self.db.flush()

        # Create memory chunks (marked for review)
        chunks, embeddings = await self.memory_service.process_meeting_memory(
            meeting, summary, None  # transcript handled separately
        )

        return {
            "chunks_created": len(chunks),
            "embeddings_created": len(embeddings),
            "status": "pending_review",
        }

    async def _generate_followup_draft(
        self,
        meeting: Meeting,
        user_id: uuid.UUID,
        analysis: Dict[str, Any],
        commitments: List[Dict[str, Any]],
    ):
        """Generate a follow-up email draft (not sent automatically)."""
        from app.models.models import FollowUpDraft

        # Get contact participants
        result = await self.db.execute(
            select(MeetingParticipant).where(MeetingParticipant.meeting_id == meeting.id)
        )
        participants = result.scalars().all()

        if not participants:
            return None

        # Get first contact for the draft
        first_contact = None
        for mp in participants:
            contact = await self.db.get(Contact, mp.contact_id)
            if contact:
                first_contact = contact
                break

        if not first_contact:
            return None

        # Check for existing draft (idempotent)
        existing = await self.db.execute(
            select(FollowUpDraft).where(
                and_(
                    FollowUpDraft.meeting_id == meeting.id,
                    FollowUpDraft.status == "draft",
                )
            )
        )
        if existing.scalar_one_or_none():
            return existing.scalar_one_or_none()

        # Generate email content using Gemini
        subject, body = await self._draft_followup_email(
            meeting, analysis, commitments, first_contact
        )

        draft = FollowUpDraft(
            id=uuid.uuid4(),
            user_id=user_id,
            contact_id=first_contact.id,
            meeting_id=meeting.id,
            subject=subject,
            body=body,
            status="draft",
        )
        self.db.add(draft)
        await self.db.flush()
        return draft

    async def _draft_followup_email(
        self,
        meeting: Meeting,
        analysis: Dict[str, Any],
        commitments: List[Dict[str, Any]],
        contact: Contact,
    ) -> Tuple[str, str]:
        """Generate follow-up email subject and body using Gemini."""
        prompt = f"""Write a professional follow-up email based on this meeting.

CONTACT: {contact.full_name}
MEETING: {meeting.title}
DATE: {meeting.meeting_date.strftime('%Y-%m-%d') if meeting.meeting_date else 'unknown'}

DECISIONS: {[d.get('description', '') for d in analysis.get('decisions', [])]}
COMMITMENTS: {[c.get('description', '') for c in commitments]}
ACTION ITEMS: {[ai.get('description', '') for ai in analysis.get('action_items', [])]}
UNRESOLVED: {analysis.get('unresolved_questions', [])}

Write a concise, professional follow-up email. Include a subject line.
Format:
Subject: <subject>

<body>"""

        try:
            text = await gemini_service.generate_text(prompt, temperature=0.4)
            if "Subject:" in text:
                parts = text.split("Subject:", 1)
                subject_line = parts[1].split("\n", 1)[0].strip()
                body = parts[1].split("\n", 1)[1].strip() if "\n" in parts[1] else ""
                return subject_line, body
            return f"Follow-up: {meeting.title}", text
        except Exception:
            return f"Follow-up: {meeting.title}", f"Thank you for meeting with {contact.full_name} on {meeting.meeting_date.strftime('%Y-%m-%d') if meeting.meeting_date else 'today'}."

    def _parse_deadline(self, deadline_str: Optional[str]) -> Optional[datetime]:
        """Parse a deadline string into a datetime."""
        if not deadline_str:
            return None
        try:
            from dateutil import parser
            return parser.parse(deadline_str)
        except Exception:
            return None


async def get_post_meeting_processor(db: AsyncSession = Depends(get_db)) -> PostMeetingProcessor:
    return PostMeetingProcessor(db)