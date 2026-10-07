from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

# postgresql+asyncpg://USERNAME:PASSWORD@HOST:PORT/DATABASE
DB_URL = "postgresql+asyncpg://promise:SECRET_PASS@localhost:5432/store_api"
async_engine = create_async_engine(DB_URL)
AsyncLocalSession = async_sessionmaker(bind=async_engine)

class Base(DeclarativeBase):
    pass

def get_db():
    db = AsyncLocalSession
    try:
        yield db
    finally:
        db.close