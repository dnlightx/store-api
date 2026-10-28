from fastapi import Depends, HTTPException
from sqlalchemy import select
from app.db.database import get_db
from app.models.products import Payment, Order

async def finalize_payment(reference, amount, currency, db = Depends(get_db)):
    
    stmt = select(Payment).where(Payment.reference == reference)
    payment = await db.scalar(stmt) # note the .scalar for 1 
    
    order_id = payment.order_id
    stmt = select(Order).where(Order.id == order_id).with_for_update()
    result = await db.scalars(stmt)
    order = result.one_or_none() # or none to correctly raise the error, if just one() then the if block is never reached
    # lock order before payment
    
    if order is None:
        raise HTTPException(404, "order not found")
    
    
    stmt = select(Payment).where(Payment.reference == reference).with_for_update().execution_options(populate_existing=True) # execution_options is to refresh the potentially populated row
    result = await db.scalars(stmt)
    payment = result.one()
    
    
    # data mismatches
    if (type(amount) is not int or amount != payment.amount or currency != "NGN" or payment.order_id != order.id or payment.amount != order.total_amount): 
        await db.rollback()
        raise HTTPException(409, "Payment data mismatch")
    
    if order.status == "paid": 
        if payment.status == "success": # in this case the payment has already been verified and this is just another webhook
            await db.rollback()
            return "payment processed already"

        raise HTTPException(400, "order paid already by another payment") # in this case another payment has already been processed for the order


    if order.status != "pending":
        await db.rollback()
        raise HTTPException(409, "Order requires reconciliation")

    if payment.status not in ("initiating", "initialized", "unknown", "pending"):
        await db.rollback()
        raise HTTPException(409, "Payment requires reconciliation")


    payment.status = "success" 
    order.status = "paid"

    await db.commit()
    return "processed"

    # we will eventually be able to remove .rollback and .commit as those will be handled when we try, and except the call

    