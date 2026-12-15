from datetime import UTC, date, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from fintrack.core.database import get_session
from fintrack.reports.schemas import MonthlyReportRead
from fintrack.reports.service import ReportService
from fintrack.shared.dates import parse_month
from fintrack.shared.dependencies import CurrentUser

router = APIRouter(prefix="/reports", tags=["reports"])

SessionDep = Annotated[AsyncSession, Depends(get_session)]


def get_report_service(session: SessionDep) -> ReportService:
    return ReportService(session)


ReportServiceDep = Annotated[ReportService, Depends(get_report_service)]


@router.get("/monthly", response_model=MonthlyReportRead)
async def monthly_report(
    user: CurrentUser,
    service: ReportServiceDep,
    month: Annotated[str | None, Query(pattern=r"^\d{4}-\d{2}$")] = None,
) -> MonthlyReportRead:
    if month is None:
        today = datetime.now(UTC).date()
        month_date = date(today.year, today.month, 1)
    else:
        month_date = parse_month(month)
    return await service.monthly_report(user, month_date)
