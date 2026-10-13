from fastapi import APIRouter, HTTPException, Depends
from app.schemas.products import ProductBase, ProductCreate, InventoryCreate
from app.db.database import get_db
from sqlalchemy import select
from app.models.products import Product, Inventory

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


@router.post("/inventory/")
async def create_inventory(payload: InventoryCreate, db = Depends(get_db)):
    id = payload.product_id
    product = await db.get(Product, id)
    if product is None:
            raise HTTPException(status_code=404, detail="product not found")
        
    inventory = await db.get(Inventory, id)
    if inventory is None:
        new_inventory = Inventory(**payload.model_dump())
        db.add(new_inventory)
        await db.commit()
        await db.refresh(new_inventory)
        return new_inventory
    else:
        return f"Inventory exists already: {inventory}"