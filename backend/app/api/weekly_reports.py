"""
Phase 6: Weekly Intelligence Reports API

Endpoints:
GET /api/reports/weekly
POST /api/reports/weekly/generate
"""

from typing import List
from uuid import UUID
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.base import get_db
from app.core.auth import get_current_user
from app.models.models import User, WeeklyReport
from app.schemas.schemas import WeeklyReportResponse
from app.services.weekly_reports import WeeklyReportGenerator, get_weekly_report_generator

router = APIRouter(prefix="/api/reports/weekly", tags=["weekly-reports"])


@router.get("", response_model=List[WeeklyReportResponse])
async def list_weekly_reports(
    limit: int = 20,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    generator: WeeklyReportGenerator = Depends(get_weekly_report_generator),
):
    """List all weekly reports for the current user."""
    return await generator.list_reports(current_user.id, limit)


@router.post("/generate", response_model=WeeklyReportResponse)
async def generate_weekly_report(
    period_start: datetime,
    period_end: datetime,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    generator: WeeklyReportGenerator = Depends(get_weekly_report_generator),
):
    """Generate a weekly report for a specific period."""
    if period_start >= period_end:
        raise HTTPException(status_code=400, detail="period_start must be before period_end")

    report = await generator.generate_report(current_user.id, period_start, period_end)
    return report


@router.post("/auto-generate", response_model=WeeklyReportResponse)
async def auto_generate_weekly_report(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    generator: WeeklyReportGenerator = Depends(get_weekly_report_generator),
):
    """Auto-generate a report for the past week."""
    report = await generator.auto_generate_for_user(current_user.id)
    if not report:
        raise HTTPException(status_code=400, detail="Could not generate report")
    return report


@router.get("/{report_id}", response_model=WeeklyReportResponse)
async def get_weekly_report(
    report_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    generator: WeeklyReportGenerator = Depends(get_weekly_report_generator),
):
    """Get a specific weekly report."""
    report = await generator.get_report(report_id)
    if not report or str(report.user_id) != str(current_user.id):
        raise HTTPException(status_code=404, detail="Report not found")
    return report