import pytest
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from app.db.database import Base
from app.models.products import Product, Order, Payment
from app.models.users import User
import uuid



TEST_DB_URL = "postgresql+asyncpg://store_test:store_test@localhost:5433/store_test"

@pytest.fixture
async def test_engine():
    assert TEST_DB_URL.endswith("/store_test") # safety guard, to never conncet to main db

    async_engine = create_async_engine(TEST_DB_URL)
    
    try:
        async with async_engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)

        yield async_engine # hands the "engine" to pytest for operations before eventually dropping the tables and disposing
        
    # Remove the test tables after each test.
    finally:
        try:
            async with async_engine.begin() as connection:
                await connection.run_sync(Base.metadata.drop_all)
        finally:
            # Close the connection pool.
            await async_engine.dispose()


@pytest.fixture
async def test_session_factory(test_engine):
    return async_sessionmaker(bind=test_engine, expire_on_commit=False) # session factory that returns the async session each time, instead of a shared one


@pytest.fixture
async def test_user(test_session_factory):
    async with test_session_factory() as db:
        user = User(name="Test Customer", email=f"test_{uuid.uuid4().hex}@example.com", hashed_password="not_a_real_password_hash", role="customer")
        db.add(user)
        await db.commit()
        await db.refresh(user)
        return user


@pytest.fixture
async def seeded_payment(test_session_factory, test_user):
    async with test_session_factory() as db:
        # Create a pending order belonging to our test user.
        order = Order(user_id=test_user.id, total_amount=150000, status="pending")
        db.add(order)
        await db.flush() 

        # create the payment with that order id
        payment = Payment(order_id=order.id, reference=f"test_{uuid.uuid4().hex}", amount=150000, status="initialized", authorization_url="https://example.com/test-checkout")

        db.add(payment)
        await db.commit()

        return {"order_id": order.id, "payment_id": payment.id, "reference": payment.reference, "amount": payment.amount}
