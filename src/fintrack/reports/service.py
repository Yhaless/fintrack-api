from datetime import date
from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession

from fintrack.reports.schemas import CategorySummary, MonthlyReportRead
from fintrack.shared.dates import format_month, month_bounds
from fintrack.transactions.models import TransactionType
from fintrack.transactions.repository import TransactionRepository
from fintrack.users.models import User


class ReportService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.transactions = TransactionRepository(session)

    async def monthly_report(self, user: User, month: date) -> MonthlyReportRead:
        start, end = month_bounds(month)

        totals = await self.transactions.sum_by_type(user.id, start, end)
        total_income = totals.get(TransactionType.INCOME, Decimal("0"))
        total_expense = totals.get(TransactionType.EXPENSE, Decimal("0"))
        balance = total_income - total_expense

        rows = await self.transactions.sum_by_category(user.id, start, end)
        by_category = [
            CategorySummary(
                category_id=row[0],
                category_name=row[1],
                category_type=row[2],
                total=row[3],
            )
            for row in rows
        ]

        return MonthlyReportRead(
            month=format_month(month),
            total_income=total_income,
            total_expense=total_expense,
            balance=balance,
            by_category=by_category,
        )
