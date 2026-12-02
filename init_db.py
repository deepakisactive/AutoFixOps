import asyncio
import uuid
from backend.core.config import settings
from backend.models import Base, User
from backend.core.security import get_password_hash
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy import select

async def init_db():
    print(f"Initializing DB at {settings.DATABASE_URL}")
    engine = create_async_engine(settings.DATABASE_URL, echo=True)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    
    session_factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
    async with session_factory() as session:
        result = await session.execute(select(User).where(User.email == "admin@autofixops.dev"))
        admin = result.scalars().first()
        if not admin:
            admin_user = User(
                id=uuid.uuid4(),
                email="admin@autofixops.dev",
                hashed_password=get_password_hash("admin"),
                role="ADMIN",
                is_active=True
            )
            session.add(admin_user)
            await session.commit()
            print("Default admin user created: admin@autofixops.dev / admin")
        else:
            print("Default admin user already exists.")
            
    print("Database initialized.")

if __name__ == "__main__":
    asyncio.run(init_db())
