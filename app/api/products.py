from fastapi import APIRouter, HTTPException, Depends
from app.schemas.products import ProductBase, ProductCreate, InventoryCreate,   OrderItemCreate, OrderCreate
from app.db.database import get_db
from sqlalchemy import select
from app.models.products import Product, Inventory, OrderItem, Order
from app.auth.dependencies import get_current_user

router = APIRouter(prefix="/products", tags=["Products"])


@router.get("/")
async def get_products(db = Depends(get_db)):
    stmt = select(Product)
    product = await db.scalars(stmt)
    all_products = product.all()
    return all_products

# get by id
@router.get("/{id}", response_model = ProductBase)
async def get_by_id(id: int, db = Depends(get_db)):  
    product = await db.get(Product, id)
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

# separating payment from creating endpoint
@router.post("/order/{order_id}/pay")
async def pay_for_order(order_id: int, db = Depends(get_db), user = Depends(get_current_user)):
    # need to add logic to prevent paid status -> failed and paid -> paid
    order = await db.get(Order, order_id)  
    if order is None:
        raise HTTPException(status_code=404, detail="order not found")
    
    if order.user_id != user.id:
        raise HTTPException(status_code=403, detail="not your order")
    
    payment_success = await process_payment(order.total_amount)
    if payment_success:
        order.status = "paid"
    else:
        order.status = "failed"
        
        # restore the inventory stock
        stmt = select(OrderItem).where(OrderItem.order_id == order.id)
        result = await db.scalars(stmt)
        items = result.all() # get all order items tied to this order
        for item in items:
            stmt = select(Inventory).where(Inventory.product_id == item.product_id)
            result = await db.scalars(stmt)
            inventory = result.first() # get the inventory of this order item
            inventory.stock += item.quantity # restore the stock
        
    await db.commit()
    return order


async def process_payment(amount: float) -> bool:
    # fake payment simulator that just returns a bool
    if amount <= 0:
        return False
    
    return True

# get all orders for that user
@router.get("/orders/")
async def get_order(user = Depends(get_current_user), db = Depends(get_db)):
    id = user.id
    stmt = select(Order).where(Order.user_id == id)
    result = await db.scalars(stmt)
    orders = result.all()
    return orders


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
      

