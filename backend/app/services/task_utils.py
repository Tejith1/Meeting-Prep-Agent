"""Shared helpers for encoding/decoding classified task metadata in ActionItem.source_reference.
Supports three classification types:
- assigned:  explicitly assigned task with a responsible owner
- discussed: task/idea discussed or needed in the meeting (may not yet have an owner)
- milestone: key deliverable, checkpoint, release, launch, or target date
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

VALID_TASK_TYPES = ["assigned", "discussed", "milestone"]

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

DEFAULT_MINUTES_BY_TYPE = {
    "assigned": 45,
    "discussed": 30,
    "milestone": 60,
}


def normalize_task_type(raw: Optional[str], has_owner: bool = False) -> str:
    if raw:
        cleaned = raw.strip().lower().replace(" ", "_").replace("-", "_")
        if cleaned in VALID_TASK_TYPES:
            return cleaned
        if any(k in cleaned for k in ("mile", "goal", "launch", "deliver", "release", "checkpoint", "target", "demo")):
            return "milestone"
        if any(k in cleaned for k in ("discuss", "propos", "idea", "suggest", "open", "explore", "follow", "unassign")):
            return "discussed"
        if any(k in cleaned for k in ("assign", "own", "commit", "action", "task")):
            return "assigned"
    return "assigned" if has_owner else "discussed"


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
        "milestone": "other",
    }
    return mapping.get(cleaned, "other")


def encode_task_meta(
    category: Optional[str] = None,
    excerpt: Optional[str] = None,
    progress_note: Optional[str] = None,
    owner_name: Optional[str] = None,
    task_type: Optional[str] = None,
    estimated_minutes: Optional[int] = None,
    scheduled_date: Optional[str] = None,
) -> str:
    payload: Dict[str, Any] = {}
    if task_type:
        payload["task_type"] = normalize_task_type(task_type, has_owner=bool(owner_name))
    if category:
        payload["category"] = normalize_category(category)
    if owner_name:
        payload["owner_name"] = str(owner_name)[:60]
    if estimated_minutes is not None:
        try:
            payload["est_min"] = max(5, min(480, int(estimated_minutes)))
        except (TypeError, ValueError):
            pass
    if scheduled_date:
        payload["sched"] = str(scheduled_date)[:32]
    if progress_note:
        payload["note"] = str(progress_note)[:90]
    if excerpt:
        payload["excerpt"] = str(excerpt)[:180]
    encoded = json.dumps(payload, ensure_ascii=False)
    if len(encoded) > 495:
        payload.pop("excerpt", None)
        encoded = json.dumps(payload, ensure_ascii=False)
    return encoded[:495]


def decode_task_meta(source_reference: Optional[str]) -> Dict[str, Any]:
    defaults: Dict[str, Any] = {
        "task_type": None,
        "category": "other",
        "excerpt": None,
        "progress_note": None,
        "owner_name": None,
        "estimated_minutes": None,
        "scheduled_date": None,
    }
    if not source_reference:
        return defaults
    s = source_reference.strip()
    if s.startswith("{"):
        try:
            data = json.loads(s)
            if isinstance(data, dict):
                return {
                    "task_type": normalize_task_type(data.get("task_type"), has_owner=bool(data.get("owner_name")))
                    if data.get("task_type")
                    else None,
                    "category": normalize_category(data.get("category")),
                    "excerpt": data.get("excerpt"),
                    "progress_note": data.get("note") or data.get("progress_note"),
                    "owner_name": data.get("owner_name"),
                    "estimated_minutes": data.get("est_min") or data.get("estimated_minutes"),
                    "scheduled_date": data.get("sched") or data.get("scheduled_date"),
                }
        except Exception:
            pass
    defaults["excerpt"] = s
    return defaults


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


def build_task_schedule(enriched_items: List[Any]) -> Dict[str, Any]:
    """
    Build a chronological, prioritized 'What To Do' schedule from enriched ActionItemResponse items.
    Groups open tasks into Overdue, Today, Tomorrow, This Week, Later, Unscheduled Discussed,
    and pulls all Milestones into a dedicated timeline.
    """
    now = datetime.utcnow()
    today = now.date()
    tomorrow = today + timedelta(days=1)
    week_end = today + timedelta(days=7)

    buckets: Dict[str, List[Dict[str, Any]]] = {
        "overdue": [],
        "today": [],
        "tomorrow": [],
        "this_week": [],
        "later": [],
        "unscheduled": [],
        "milestones": [],
        "completed": [],
    }

    def _to_dict(item: Any) -> Dict[str, Any]:
        return item.model_dump(mode="json") if hasattr(item, "model_dump") else dict(item)

    def _sort_key(item: Any):
        dl = getattr(item, "deadline", None)
        dl_date = dl.date() if dl else (today + timedelta(days=365))
        t_type = getattr(item, "task_type", "discussed") or "discussed"
        type_rank = 0 if t_type == "milestone" else (1 if t_type == "assigned" else 2)
        prio = getattr(item, "priority", 3) or 3
        return (dl_date, prio, type_rank)

    sorted_items = sorted(enriched_items, key=_sort_key)

    # Assign suggested time-of-day blocks for open tasks
    slot_labels = ["Morning (9–11 AM)", "Midday (11 AM–1 PM)", "Afternoon (2–4 PM)", "Late Afternoon (4–6 PM)"]
    slot_idx = 0

    for item in sorted_items:
        d = _to_dict(item)
        t_type = d.get("task_type") or ("assigned" if d.get("owner_id") or d.get("owner_name") else "discussed")
        d["task_type"] = t_type
        d["estimated_minutes"] = d.get("estimated_minutes") or DEFAULT_MINUTES_BY_TYPE.get(t_type, 30)

        status = (d.get("status") or "pending").lower()
        if status in ("completed", "cancelled"):
            buckets["completed"].append(d)
            continue

        if t_type == "milestone":
            buckets["milestones"].append(d)

        dl_raw = getattr(item, "deadline", None)
        sched_raw = d.get("scheduled_date")
        target_date = None
        if dl_raw is not None:
            target_date = dl_raw.date()
        elif sched_raw:
            try:
                target_date = datetime.fromisoformat(str(sched_raw).replace("Z", "")).date()
            except Exception:
                target_date = None

        if target_date is None:
            d["suggested_slot"] = slot_labels[slot_idx % len(slot_labels)]
            slot_idx += 1
            buckets["unscheduled"].append(d)
        elif target_date < today:
            d["suggested_slot"] = "Do Immediately"
            buckets["overdue"].append(d)
        elif target_date == today:
            d["suggested_slot"] = slot_labels[len(buckets["today"]) % len(slot_labels)]
            buckets["today"].append(d)
        elif target_date == tomorrow:
            d["suggested_slot"] = slot_labels[len(buckets["tomorrow"]) % len(slot_labels)]
            buckets["tomorrow"].append(d)
        elif target_date <= week_end:
            d["suggested_slot"] = target_date.strftime("%A")
            buckets["this_week"].append(d)
        else:
            d["suggested_slot"] = target_date.strftime("%b %d")
            buckets["later"].append(d)

    total_open_minutes = sum(
        (x.get("estimated_minutes") or 30)
        for k in ("overdue", "today", "tomorrow", "this_week", "later", "unscheduled")
        for x in buckets[k]
    )
    return {
        "generated_at": now.isoformat(),
        "summary": {
            "total": len(enriched_items),
            "assigned_count": sum(1 for i in enriched_items if (getattr(i, "task_type", None) or "discussed") == "assigned"),
            "discussed_count": sum(1 for i in enriched_items if (getattr(i, "task_type", None) or "discussed") == "discussed"),
            "milestone_count": sum(1 for i in enriched_items if (getattr(i, "task_type", None) or "discussed") == "milestone"),
            "overdue_count": len(buckets["overdue"]),
            "today_count": len(buckets["today"]),
            "this_week_count": len(buckets["this_week"]) + len(buckets["tomorrow"]),
            "completed_count": len(buckets["completed"]),
            "estimated_total_minutes": total_open_minutes,
        },
        "buckets": buckets,
    }
