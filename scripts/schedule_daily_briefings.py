#!/usr/bin/env python3
"""
Daily briefing scheduler script.
Run via cron or any scheduler to generate meeting briefings.

Usage:
    python scripts/schedule_daily_briefings.py
"""

import asyncio
import sys
import os

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.preparation_service import BriefingScheduler, PreparationService
from backend.commitment_service import InMemoryCommitmentStorage


async def main():
    """Generate briefings for tomorrow's upcoming meetings."""
    print("Generating daily briefings...")

    # Create services with stub implementations
    # TODO: Replace InMemoryCommitmentStorage with database implementation
    service = PreparationService(
        commitment_storage=InMemoryCommitmentStorage()
    )
    scheduler = BriefingScheduler(service)

    briefings = await scheduler.daily_check()

    if briefings:
        print(f"Generated {len(briefings)} briefings:")
        for b in briefings:
            print(f"  - {b.meeting_title} ({b.meeting_date})")
    else:
        print("No upcoming meetings for tomorrow")

    return 0


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)