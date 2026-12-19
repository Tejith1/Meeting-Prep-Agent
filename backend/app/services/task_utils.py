"""Shared helpers for encoding/decoding classified task metadata in ActionItem.source_reference."""

from __future__ import annotations

import json
from datetime import datetime
from typing import Any, Dict, Optional

VALID_CATEGORIES = [
    "engineering",
    "follow_up",
    "client_comms",
    "research",
    "review",
    "design",
    "scheduling",
    "documentation",
    "decision_needed",
    "other",
]

PROGRESS_BY_STATUS = {
    "pending": 0,
    "in_progress": 50,
    "blocked": 25,
    "review": 75,
    "completed": 100,
    "cancelled": 0,
    "overdue": 15,
}


def normalize_category(raw: Optional[str]) -> str:
    if not raw:
        return "other"
    cleaned = raw.strip().lower().replace(" ", "_").replace("-", "_")
    if cleaned in VALID_CATEGORIES:
        return cleaned
    mapping = {
        "dev": "engineering",
        "code": "engineering",
        "bug": "engineering",
        "feature": "engineering",
        "technical": "engineering",
        "followup": "follow_up",
        "follow-up": "follow_up",
        "email": "client_comms",
        "call": "client_comms",
        "outreach": "client_comms",
        "meeting": "scheduling",
        "schedule": "scheduling",
        "calendar": "scheduling",
        "doc": "documentation",
        "docs": "documentation",
        "report": "documentation",
        "decision": "decision_needed",
        "approve": "review",
        "approval": "review",
        "qa": "review",
        "ui": "design",
        "ux": "design",
    }
    return mapping.get(cleaned, "other")


def encode_task_meta(
    category: Optional[str] = None,
    excerpt: Optional[str] = None,
    progress_note: Optional[str] = None,
    owner_name: Optional[str] = None,
) -> str:
    payload: Dict[str, Any] = {}
    if category:
        payload["category"] = normalize_category(category)
    if owner_name:
        payload["owner_name"] = str(owner_name)[:80]
    if progress_note:
        payload["note"] = str(progress_note)[:120]
    if excerpt:
        payload["excerpt"] = str(excerpt)[:220]
    encoded = json.dumps(payload, ensure_ascii=False)
    if len(encoded) > 495:
        payload.pop("excerpt", None)
        encoded = json.dumps(payload, ensure_ascii=False)
    return encoded[:495]


def decode_task_meta(source_reference: Optional[str]) -> Dict[str, Optional[str]]:
    if not source_reference:
        return {"category": "other", "excerpt": None, "progress_note": None, "owner_name": None}
    s = source_reference.strip()
    if s.startswith("{"):
        try:
            data = json.loads(s)
            if isinstance(data, dict):
                return {
                    "category": normalize_category(data.get("category")),
                    "excerpt": data.get("excerpt"),
                    "progress_note": data.get("note") or data.get("progress_note"),
                    "owner_name": data.get("owner_name"),
                }
        except Exception:
            pass
    return {"category": "other", "excerpt": s, "progress_note": None, "owner_name": None}


def compute_progress_percent(status: Optional[str]) -> int:
    return PROGRESS_BY_STATUS.get((status or "pending").lower(), 0)


def is_task_overdue(status: Optional[str], deadline: Optional[datetime]) -> bool:
    if not deadline:
        return False
    if (status or "").lower() in ("completed", "cancelled"):
        return False
    now = datetime.utcnow()
    dl = deadline.replace(tzinfo=None) if getattr(deadline, "tzinfo", None) else deadline
    return dl < now
