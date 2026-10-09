import asyncio
from app.db.database import Base, async_engine
from app.models.products import Product
from app.models.users import User

# Base.metadata.create_all(async_engine)

# change the creation to async since our engine is async
async def create_table():
    async with async_engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    print("tables created")


asyncio.run(create_table())