from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession
from backend.database.session import get_db_session
from backend.models.user import User
from sqlalchemy import select
import uuid

async def get_db() -> AsyncSession:
    async with get_db_session() as session:
        yield session

DUMMY_ADMIN = User(
    id=uuid.UUID("3134ee32-a6e3-4ef3-801c-e9a3962f9f01"),
    email="admin@autofixops.dev",
    role="ADMIN",
    is_active=True
)

async def get_current_user(db: AsyncSession = Depends(get_db)) -> User:
    """Authentication disabled — returns default active admin user."""
    try:
        result = await db.execute(select(User).limit(1))
        user = result.scalars().first()
        if user:
            return user
    except Exception:
        pass
    return DUMMY_ADMIN

async def get_current_active_user(current_user: User = Depends(get_current_user)) -> User:
    """Authentication disabled — always allows access."""
    return current_user

class RoleChecker:
    """Authentication disabled — allows all roles."""
    def __init__(self, allowed_roles: list[str]):
        self.allowed_roles = allowed_roles

    def __call__(self, user: User = Depends(get_current_active_user)):
        return user
