from fastapi import APIRouter, Request, Depends, HTTPException
from sqlalchemy import select
import hashlib, hmac, json, os
from app.db.database import get_db
from app.models.products import Payment, Order

router = APIRouter()


# paystack webhook for verification
@router.post("/webhooks/paystack")
async def paystack_webhook(request: Request, db=Depends(get_db)):
    raw_body = await request.body()
    supplied_signature = request.headers.get("x-paystack-signature")

    secret_key = os.environ["PAYSTACK_API_KEY"].encode()
    expected_signature = hmac.new(secret_key, raw_body, hashlib.sha512).hexdigest()

    if not supplied_signature or not hmac.compare_digest(supplied_signature, expected_signature): # if invalid supplied signature or expected doesnt match with supplied, raise error
        raise HTTPException(status_code=401, detail="Invalid signature")

    # parse the event after json.loads to get dict
    try:
        event = json.loads(raw_body)
    except (ValueError, UnicodeDecodeError):
        raise HTTPException(400, "invalid webhook JSON")

    if event.get("event") != "charge.success":
        return {"received": True}

    data = event.get("data")

    if not isinstance(data, dict):
        raise HTTPException(400, "Missing transaction data")

    reference = data.get("reference")
    amount = data.get("amount")
    currency = data.get("currency")

    # Only process an explicitly successful charge.
    if data.get("status") != "success":
        return {"received": True}

    if not isinstance(reference, str):
        raise HTTPException(400, "Missing payment reference")


    payment = await db.scalar(select(Payment).where(Payment.reference == reference))

    if payment is None:
        raise HTTPException(503, "Payment reconciliation required")

    order_id = payment.order_id # save that value before locking


    stmt = select(Order).where(Order.id == order_id).with_for_update()
    result = await db.scalars(stmt)
    order = result.one()

    stmt = select(Payment).where(Payment.reference == reference)
    result = await db.scalars(stmt)
    payment = result.one()


    if (type(amount) is not int or amount != payment.amount or currency != "NGN" or payment.order_id != order.id or payment.amount != order.total_amount): # check for data mismatches
        # amount is not int, currency is not ngn, order id mismatch, amount mismatch.
        await db.rollback() # undo changes, release lock
        raise HTTPException(409, "Payment data mismatch")

    if order.status == "paid":
        if payment.status == "success":
            await db.rollback()
            return {"received": True, "duplicate": True}

        await db.rollback()
        raise HTTPException(409, "Conflicting successful payment") # that is oder is paid but payment is not successful

    if order.status != "pending":
        await db.rollback()
        raise HTTPException(409, "Order requires reconciliation")

    if payment.status == "failed":
        await db.rollback()
        raise HTTPException(409, "Payment requires reconciliation")

    # if we reach here then we mark the order and payment as paid and succesful
    payment.status = "success" 
    order.status = "paid"

    await db.commit()
    return {"received": True, "processed": True}