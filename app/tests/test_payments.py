import pytest
from unittest.mock import AsyncMock
from app.models.products import Order, Payment
from app.services.payment_finalization import finalize_payment

@pytest.mark.asyncio # actually unecessary since we asyncio is already set to auto in ini  
async def test_finalize_payment(test_session_factory, seeded_payment):
    reference = seeded_payment["reference"]
    amount = seeded_payment["amount"]

    async with test_session_factory() as db:
        first = await finalize_payment(reference=reference, amount=amount, currency="NGN", db=db)
        second = await finalize_payment(reference=reference, amount=amount, currency="NGN", db=db) # second to test idempotency

        assert first == "processed"
        assert second == "payment processed already"

    # Check persistent state independently.
    async with test_session_factory() as db:
        order = await db.get(Order, seeded_payment["order_id"])
        payment = await db.get(Payment, seeded_payment["payment_id"])

        assert order.status == "paid"
        assert payment.status == "success"

from fastapi import HTTPException

async def test_finalize_wrong_amount(test_session_factory, seeded_payment):
    async with test_session_factory() as db:
        with pytest.raises(HTTPException) as exception: # we expect an error as the amount finalzed is different from the actual order amount. we raise exception with pytest
            await finalize_payment(reference=seeded_payment["reference"], amount=100000, currency="NGN", db=db)

        assert exception.value.status_code == 409

    async with test_session_factory() as db:
        order = await db.get(Order, seeded_payment["order_id"])
        payment = await db.get(Payment, seeded_payment["payment_id"])

        assert order.status == "pending"
        assert payment.status == "initialized"
        
# @pytest.mark.asyncio
# async def test_unpaid_transaction(client, test_order, test_payment, monkeypatch):
#     # we test a transaction that has not yet been paid
    
#     # AsyncMock creates a fake async function.
#     fake_verify = AsyncMock(return_value={"reference": test_payment.reference,"amount": test_payment.amount,"currency": "NGN","status": "pending",})

#     monkeypatch.setattr("app.api.products.verify_order_payment", fake_verify)

#     response = await client.post(f"/products/payments/{test_payment.reference}/verify")

#     assert response.status_code == 200
#     assert response.json()["status"] == "pending" # assert status of pending, as pending trasnsaction never be "paid"

#     # TODO:
#     # Refresh the database objects using the test DB.
#     # Assert order.status == "pending".
#     # Assert payment.status != "success".

#     # Ensure the external service was called once.
#     fake_verify.assert_awaited_once()


