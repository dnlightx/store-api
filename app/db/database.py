from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

DB_URL = ""
engine = create_async_engine(DB_URL)
AsyncLocalSession = async_sessionmaker(bind=engine)

class Base(DeclarativeBase):
    pass

Base.metadata.create_all(engine)

def get_db():
    db = AsyncLocalSession
    try:
        yield db
    finally:
        db.close