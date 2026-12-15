from fastapi import APIRouter

from fintrack.shared.dependencies import CurrentUser
from fintrack.users.schemas import UserRead

router = APIRouter(prefix="/users", tags=["users"])


@router.get("/me", response_model=UserRead)
async def get_me(user: CurrentUser) -> UserRead:
    return UserRead.model_validate(user)
