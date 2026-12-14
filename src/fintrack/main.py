from fastapi import FastAPI

from fintrack.core.config import get_settings
from fintrack.health.router import router as health_router

settings = get_settings()

app = FastAPI(
    title="FinTrack API",
    version="0.1.0",
    description="API de finanças pessoais multiusuário",
)

app.include_router(health_router)
