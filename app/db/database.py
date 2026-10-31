from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase
import os
from dotenv import load_dotenv

load_dotenv()
# postgresql+asyncpg://USERNAME:PASSWORD@HOST:PORT/DATABASE
DB_URL = os.getenv("DB_URL")

async_engine = create_async_engine(DB_URL)
AsyncLocalSession = async_sessionmaker(bind=async_engine)

class Base(DeclarativeBase):
    pass

async def get_db():
    db = AsyncLocalSession()
    try:
        yield db
    finally:
        await db.close()
# needed to make the function async and add await to the db.close()
# will eventually change to async with as
