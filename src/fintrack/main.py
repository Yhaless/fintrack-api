from fastapi import FastAPI

from fintrack.accounts.router import router as accounts_router
from fintrack.auth.router import router as auth_router
from fintrack.budgets.router import router as budgets_router
from fintrack.categories.router import router as categories_router
from fintrack.core.config import get_settings
from fintrack.core.exceptions import register_exception_handlers
from fintrack.health.router import router as health_router
from fintrack.reports.router import router as reports_router
from fintrack.transactions.router import router as transactions_router
from fintrack.users.router import router as users_router

settings = get_settings()

app = FastAPI(
    title="FinTrack API",
    version="0.1.0",
    description="API de finanças pessoais multiusuário",
)

register_exception_handlers(app)

app.include_router(health_router)
app.include_router(auth_router)
app.include_router(users_router)
app.include_router(accounts_router)
app.include_router(categories_router)
app.include_router(transactions_router)
app.include_router(budgets_router)
app.include_router(reports_router)
