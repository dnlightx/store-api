from fastapi import APIRouter, Request, Depends, HTTPException, logger
from sqlalchemy import select
import hashlib, hmac, json, os
from app.db.database import get_db
from app.models.products import Payment, Order
from app.services.payment_finalization import finalize_payment
# logging
import logging

logger = logging.getLogger(__name__)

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

    try:
        result = await finalize_payment(db=db, reference=data["reference"], amount=data["amount"], currency=data["currency"])

    except Exception as exc:
        await db.rollback()

        logger.warning(f"Payment conflict: {exc}") 

        raise HTTPException(status_code=503, detail="Payment requires reconciliation")

    return {"received": True, "result": result}