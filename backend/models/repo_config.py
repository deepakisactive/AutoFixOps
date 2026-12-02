from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy import String, Boolean, Text
from backend.database.base import Base, TimestampMixin


class RepositoryConfig(Base, TimestampMixin):
    __tablename__ = "repository_configs"

    repository: Mapped[str] = mapped_column(String, unique=True, index=True, nullable=False)
    default_branch: Mapped[str] = mapped_column(String, default="main", nullable=False)
    github_token: Mapped[str] = mapped_column(Text, nullable=False)
    webhook_secret: Mapped[str | None] = mapped_column(Text, nullable=True)
    gemini_api_key: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
