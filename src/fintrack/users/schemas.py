from uuid import UUID

from pydantic import BaseModel, EmailStr


class UserRead(BaseModel):
    id: UUID
    email: EmailStr
    is_active: bool
    is_admin: bool

    model_config = {"from_attributes": True}
