#!/usr/bin/env python3
"""
Weekly digest scheduler script.
Generate weekly overview of upcoming meetings.

Usage:
    python scripts/schedule_weekly_digest.py
"""

import asyncio
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.preparation_service import BriefingScheduler, PreparationService
from backend.commitment_service import InMemoryCommitmentStorage


async def main():
    """Generate weekly digest of all upcoming meetings."""
    print("Generating weekly digest...")

    service = PreparationService(
        commitment_storage=InMemoryCommitmentStorage()
    )
    scheduler = BriefingScheduler(service)

    briefings = await scheduler.weekly_digest()

    if briefings:
        print(f"Weekly overview of {len(briefings)} upcoming meetings:")
        for b in briefings:
            print(f"  - {b.meeting_title} ({b.meeting_date})")
    else:
        print("No upcoming meetings for this week")

    return 0


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)