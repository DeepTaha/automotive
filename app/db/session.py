from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker

from app.core.config import settings

# actual connection to your database
engine = create_async_engine(settings.DATABASE_URL, future=True, echo=False)
# session
AsyncSessionLocal = sessionmaker(
    bind=engine,
    expire_on_commit=False,
    class_=AsyncSession,
)

# dependency and it will be used inside the routes
async def get_db():
    async with AsyncSessionLocal() as session:
        yield session
