from fastapi import APIRouter, HTTPException, Depends, Query
from app.schemas.products import ProductBase, ProductCreate, InventoryCreate, OrderItemCreate, OrderCreate
from app.db.database import get_db
from sqlalchemy import select
from app.models.products import Product, Inventory, OrderItem, Order, Payment
from app.auth.dependencies import get_current_user
from uuid import uuid4
from app.services.paystack import initialise_payment, verify_payment
import httpx
from app.services.payment_finalization import finalize_payment
from typing import Literal
from collections import defaultdict
from sqlalchemy.orm import selectinload
from app.services.product_cache import get_product_cache
# logging
import logging
from app.services.rate_limiter import rate_limit_products

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/products", tags=["Products"])


@router.get("/", dependencies=[Depends(rate_limit_products)])
async def get_products(db = Depends(get_db), limit: int = Query(20, ge=1, le = 100), offset: int = Query(0, ge=0), search: str = Query(None, min_length=1), min_price: int = Query(None, ge=0), max_price: int = Query(None, ge=0), sort_by: Literal["id", "price", "title"] = "id", sort_order: Literal["asc", "desc"] = "asc"): 
    # limit: 1 <= x <= 100, default of 20. offset, default of 0, greater or equal to 0. search by keyword would be str, def of none or at least 1 char
    # sort by min and max price, sort by price id or title def of id, and then asc or desc
    
    stmt = select(Product)
    
    # build the stmt before executing db query 
    if search is not None:
        stmt = stmt.where(Product.title.ilike(f"%{search}%"))

    if min_price is not None:
        stmt = stmt.where(Product.price >= min_price)

    if max_price is not None:
        stmt = stmt.where(Product.price <= max_price)

    if min_price is not None and max_price is not None and min_price > max_price: # min price must be less than max price, still have to make sure both are not none, we can compare val of none >
        raise HTTPException(status_code=422, detail="min_price cannot exceed max_price")
    
    columns = {"id": Product.id, "price": Product.price, "title": Product.title}
    column_to_sort = columns[sort_by] # select by the provided str from the dict
    
    if sort_order == "desc":
        stmt = stmt.order_by(column_to_sort.desc(), Product.id.desc()) # sort by column, then by id
    else:
        stmt = stmt.order_by(column_to_sort.asc(), Product.id.asc())   
    
    stmt = stmt.limit(limit).offset(offset)
    product = await db.scalars(stmt)    
    all_products = product.all()
    return all_products

# get by id
@router.get("/{id}", response_model = ProductBase)
async def get_by_id(id: int, db = Depends(get_db)):  
    product = await get_product_cache(id, db)
    
    if product is None:
        raise HTTPException(status_code=404, detail="product not found")
    return product
    

# create a product
@router.post("/", response_model = ProductBase)
async def create_product(payload: ProductCreate, db = Depends(get_db)):
    new_data = payload.model_dump()
    new_product = Product(**new_data)
    db.add(new_product)
    await db.commit()
    await db.refresh(new_product)
    return new_product


# del a product
@router.delete("/{id}")
async def del_product(id: int, db = Depends(get_db)):
    product = await db.get(Product, id)
    if product is None:
        raise HTTPException(status_code=404, detail="product not found")
    
    await db.delete(product)
    await db.commit()

#create an inventory
@router.post("/inventory/")
async def create_inventory(payload: InventoryCreate, db = Depends(get_db)):
    product = await db.get(Product, payload.product_id)
    if product is None:
            raise HTTPException(status_code=404, detail="product not found")
        
    stmt = select(Inventory).where(Inventory.product_id == payload.product_id)
    result = await db.scalars(stmt)
    inventory = result.first()
    if inventory is None:
        new_inventory = Inventory(**payload.model_dump())
        db.add(new_inventory)
        await db.commit()
        await db.refresh(new_inventory)
        return new_inventory
    else:
        return f"Inventory exists already: {inventory}"
    
# to get all inventories
@router.get("/inventory/")
async def get_inventory(db = Depends(get_db)):
    stmt = select(Inventory)
    result = await db.scalars(stmt)
    inventory = result.all()
    return inventory


@router.post("/order/")
async def create_order(payload: OrderCreate, db = Depends(get_db), user = Depends(get_current_user)):
    try:
        total_price = 0
        for item in payload.items:
            product = await db.get(Product, item.product_id)
            if product is None:
                raise HTTPException(status_code=404, detail="product not found")
                
            
            # for checking valid inventory
            stmt = select(Inventory).where(Inventory.product_id == item.product_id).with_for_update() # with for update is locking that inventory row for that transaction. this helps with concurrency. *select for update
            result = await db.scalars(stmt)
            inventory = result.first()
            if inventory is None:
                raise HTTPException(status_code=404, detail="inventory not found")
            
            # checking valid order quantity
            available_stock = inventory.stock
            if item.quantity > available_stock:
                raise HTTPException(status_code=400, detail=f"exceeded available stock. available stock: {available_stock}")
            
            total_price += product.price * item.quantity # calculate price by quantity because a user can order multiple units of an item
            inventory.stock -= item.quantity
            
        new_order = Order(user_id = user.id, total_amount = total_price)
        db.add(new_order)
        await db.flush() # should be flush instead because the order is still pending and we don't want to finalise the order yet. well we're inserting without fully commiting, just so we can get order id
        
        # we have made sure the items are valid, and created the order, so we also create the order items for each item in items
        for item in payload.items:
            product = await db.get(Product, item.product_id) # this is bad practice because im querying postgres twice
            new_item = OrderItem(order_id = new_order.id, product_id = item.product_id, quantity = item.quantity, price = product.price)
            db.add(new_item)
        
        await db.commit()
        return f"Order created: {new_order}"
        
    except Exception:
        await db.rollback()
        raise


# get all orders for that user
@router.get("/orders/")
async def get_order(user = Depends(get_current_user), db = Depends(get_db)):
    id = user.id
    stmt = select(Order).where(Order.user_id == id)
    result = await db.scalars(stmt)
    orders = result.all()
    return orders


# get all order items for that user
@router.get("/orderitems/")
async def get_order(user = Depends(get_current_user), db = Depends(get_db), limit: int = Query(20, ge = 1, le = 100), offset: int = Query(0, ge=0)): 
    # with pagination and query optimization to avoid n+1 problem
    
    stmt = select(Order).where(Order.user_id == user.id).order_by(Order.id.desc()).limit(limit).offset(offset)
    result = await db.scalars(stmt)
    all_orders = result.all()
    
    if not all_orders:
        return {"items": [], "limit": limit, "offest": offset}
    
    order_ids = [order.id for order in all_orders]
    
    stmt = select(OrderItem).where(OrderItem.order_id.in_(order_ids)) # this builds a query to get all items that match all order ids
    # this avoid n+1 because we dont run a query to get the items for "each order"
    result = await db.scalars(stmt)
    order_items = result.all()
    
    items_by_orderid = defaultdict(list)
    for item in order_items:
        items_by_orderid[item.order_id].append(item) # we group each item by orderid 
    
    result = []
    for order in all_orders:
        result.append({"id": order.id, "items": [item for item in items_by_orderid[order.id]]})

    return {"items": result, "limit": limit, "offest": offset}

    # batching version with .options(selectinload(Order.items))
    
    stmt = select(Order).options(selectinload(Order.items)).where(Order.user_id == user.id).order_by(Order.id.desc()).limit(limit).offset(offset)
    result = await db.scalars(stmt)
    all_orders = result.all()
    
    if not all_orders:
        return {"items": [], "limit": limit, "offest": offset}

    result = []
    for order in all_orders:
        # result.append({"id": order.id, "items": [item for item in items_by_orderid[order.id]]})
        result.append({"itmes": [item for item in order.items]})
    
    return {"items": result, "limit": limit, "offest": offset}


# get by order id
@router.get("/orders/{order_id}")
async def get_order_byid(order_id: int, user = Depends(get_current_user), db = Depends(get_db)):
    id = user.id
    stmt = select(Order).where(Order.user_id == id, Order.id == order_id)
    result = await db.scalars(stmt)
    order = result.first()
    
    if order is None:
        raise HTTPException(status_code=404, detail="order not found")
    
    # get the order items for that order aswell
    stmt = select(OrderItem).where(OrderItem.order_id == order_id)
    result = await db.scalars(stmt)
    all_itmes = result.all()
    return {"Order": order, "Items": all_itmes}
      



# payment
@router.post("/order/{order_id}/pay")
async def pay_for_order(order_id: int, db = Depends(get_db), user = Depends(get_current_user)):
    stmt = select(Order).where(Order.id == order_id).with_for_update()
    result = await db.scalars(stmt)
    order = result.first()
    
    # check order status first
    if order is None:
        raise HTTPException(status_code=404, detail="order not found")
    
    if order.user_id != user.id:
        raise HTTPException(status_code=403, detail="not your order")
        
    if order.status == "paid":
        raise HTTPException(status_code=409, detail="order paid already")
    
    if order.status == "cancelled":
        raise HTTPException(status_code=409, detail="order cancelled")
    
    # we dont check order status for pending, cause orders are pending by default when created, and does not that a payment has actually been initiated. we confirm from the payment table
    
    # get payment
    stmt = select(Payment).where(Payment.order_id == order_id).order_by(Payment.id.desc()).limit(1) # this guarantees it's the most recent payment trial
    result = await db.scalars(stmt)
    payment = result.first()
    
    if payment is not None:
    # we'll need rollbacks to release the locked row and abandon any unsaved changes and end the transaction
        if payment.status == "initiating" or payment.status == "unknown":
            reference = payment.reference
            
            await db.rollback()
            
            return {"reference": reference, "status": "pending_reconciliation", "message": "checking initialization status"}
            
                
        if payment.status == "initialized": # return the checkout and url instead of creating a new payment
            response_data = {"reference": payment.reference, "auth_url": payment.authorization_url, "status": "initialized"}
            await db.rollback()
            return response_data
        
        if payment.status == "success":
            await db.rollback()
            raise HTTPException(status_code=409, detail="Payment has been made") 
        
        if payment.status == "failed":
            pass # as good as the payment doesnt exist, so create a new one. and keep the current row as locked, no need for rollback()
        
        
    # reaching here means payment doesnt exist so we then create one
    
    #  unique refrence
    reference = uuid4().hex
    
    email = user.email
    amount = order.total_amount
    
    payment = Payment(order_id = order_id, reference = reference, amount = amount, status = "initiating")
    db.add(payment)
    await db.commit() # commit to realease the row lock during external http request
    
    try:
        data = await initialise_payment(email = email, amount = amount, reference = reference)
        
    except (httpx.TimeoutException, httpx.RequestError, httpx.HTTPStatusError): # if something goes wrong, lock that row and chnage it's status to unknown
        stmt = select(Payment).where(Payment.reference == reference).with_for_update()
        result = await db.scalars(stmt)
        saved_payment = result.one() # .one() because we're looking for only 1 result and it raises result not found compared to .first()'s None
        
        if saved_payment.status == "initiating":
            saved_payment.status = "unknown"
            
        await db.commit()
        
        return {"reference": reference, "status": "pending_reconciliation", "message": "payemnt outcome not yet known"}
    
    # if we reach here then all is good and we've "initialsed the payment", so we then save the paystack's response, save the auth url
    if data["reference"] != reference:
        raise HTTPException(status_code=502, detail="payment mismatch")
    
    stmt = select(Payment).where(Payment.reference == reference).with_for_update()
    result = await db.scalars(stmt)
    saved_payment = result.one()
    
    if saved_payment.status == "initiating":
        saved_payment.authorization_url = data["authorization_url"]
        saved_payment.status = "initialized"
        
        await db.commit()
        
        return {"reference": reference, "authorization_url": data["authorization_url"], "status": "initialized"} # return a 200 response, fully good here and initiated

    # if the status was changed by another request
    current_status = saved_payment.status
    
    await db.rollback()
    return {"reference": reference, "status": current_status, "message": "payment state changed"}
    
    
@router.post("/payments/{reference}/verify")
async def verify_order_payment(reference: str, user = Depends(get_current_user), db = Depends(get_db)):
    stmt = select(Payment).where(Payment.reference == reference)
    payment = await db.scalar(stmt) # changed to scalar
    if payment is None:
        raise HTTPException(status_code=404, detail="payment not found")
    
    order = await db.get(Order, payment.order_id)
    if order is None or user.id != order.user_id:
        raise HTTPException(status_code=404, detail="order not found")
    
    expected_amount = payment.amount
    order_id = order.id # save values before rollback or commit
    
    await db.rollback() # release because we want to call an external api, paystack
    
    try:
        data = await verify_payment(reference) # this returns the transaction dict of keys reference, amount, currency etc
    except httpx.HTTPError: # in the case of a timeout or http error
        raise HTTPException(status_code=501, detail="payment verification failed. try again later")
    
    # first try to get the status
    status = data.get("status")
    
    if status != "success":
        return {"reference": reference, "status": status}
    
    # then continue if the status is success
    try:
        result = await finalize_payment(db=db, reference=data["reference"], amount=data["amount"], currency=data["currency"])

    except Exception as exc:
        await db.rollback()

        logger.warning(f"Payment conflict: {exc}") 

        raise HTTPException(status_code=503, detail="Payment requires reconciliation")

    return {"reference": reference, "result": result}
     
     
     
    #old manual check
         
    # example limited response from paystack docs: {
#   "status": true,
#   "message": "Verification successful",
#   "data": {
#     "id": 4099260516,
#     "domain": "test",
#     "status": "success",
#     "reference": "re4lyvq3s3",
#     "receipt_number": null,
#     "amount": 40333,
#     "message": null,
#     "gateway_response": "Successful",
    
    # # then we verify those fields:
    # if transaction.get("reference") != reference or transaction.get("amount") != expected_amount or transaction.get("currency") != "NGN":
    #     raise HTTPException(status_code=502, detail="data mismatch")
    
    # # by here the fields are good, we then check the actual status
    # # example statuses from docs: abandoned, failed, ongoing, pending, processing, queued, reversed, success
    

    
    # # so proceed with transaction if status is success
    # stmt = select(Order).where(Order.id == order_id).with_for_update() # lock order withforupdate
    
    # locked_order = (await db.scalars(stmt)).one()
    
    # stmt = select(Payment).where(Payment.reference == reference).with_for_update()
    # locked_payment = (await db.scalars(stmt)).one() # lock payment aswell
    
    # # sanity check just to make sure the status hasn't been changed already during the time we were locking
    # if locked_order.status == "paid":
    #     await db.rollback()
    #     return {"reference": reference, "status": "already paid"}


    # if locked_order.status != "pending":
    #     await db.rollback()
    #     raise HTTPException(status_code=409, detail="oder pending")
    
    # # at this stage we can breathe and mark payment as successful
    # locked_payment.status = "success"
    # locked_order.status = "paid"
    
    # order_id = locked_order.id # save before commiting
    
    # await db.commit()
    
    # return {"reference": reference, "status": "success", "order id": order_id}

