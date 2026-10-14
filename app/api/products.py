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
    total_price = 0
    for item in payload.items:
        product = await db.get(Product, item.product_id)
        if product is None:
                raise HTTPException(status_code=404, detail="product not found")
            
        total_price += product.price # for price
        
        # for stock
        stmt = select(Inventory).where(Inventory.product_id == item.product_id)
        result = await db.scalars(stmt)
        inventory = result.first()
        available_stock = inventory.stock
        if payload.quantity > available_stock:
            return "exceeded available stock"
    
        inventory.stock -= item.quantity
        
    new_order = Order(user_id = user.id, total_amount = total_price)
    db.add(new_order)
    db.commit()
    
    for item in payload.items:
        product = await db.get(Product, item.product_id)
        new_item = OrderItem(order_id = new_order.id, product_id = item.product_id, quantity = item.quantity, price = product.price)
        db.add(new_item)
        db.commit()

# incomplete but this is the base model


# base model for order item which i used to build up the order, we must create order, before each order item
# @router.post("/order_item/")
# async def order_item(payload: OrderItemCreate, db = Depends(get_db)):
#     product = await db.get(Product, payload.product_id)
#     if product is None:
#             raise HTTPException(status_code=404, detail="product not found")

#     stmt = select(Inventory).where(Inventory.product_id == payload.product_id)
#     result = await db.scalars(stmt)
#     inventory = result.first()
#     available_stock = inventory.stock
#     if payload.quantity > available_stock:
#         return "exceeded available stock"
    
#     inventory.stock -= payload.quantity
#     new_order = OrderItem(**payload.model_dump())
#     db.add(new_order)
#     await db.commit()
#     await db.refresh(new_order)
#     return f"order created: {new_order}"