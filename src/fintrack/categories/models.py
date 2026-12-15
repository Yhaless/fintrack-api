import uuid
from enum import StrEnum

from sqlalchemy import Enum as SAEnum
from sqlalchemy import ForeignKey, Index, String, text
from sqlalchemy.orm import Mapped, mapped_column

from fintrack.shared.models import Base, TimestampMixin, UUIDMixin


class CategoryType(StrEnum):
    INCOME = "income"
    EXPENSE = "expense"


class Category(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "categories"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    type: Mapped[CategoryType] = mapped_column(
        SAEnum(CategoryType, name="category_type"), nullable=False
    )

    __table_args__ = (
        Index("ix_categories_user_id_lower_name", "user_id", text("lower(name)"), unique=True),
    )
