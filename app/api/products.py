from fastapi import APIRouter, HTTPException
from app.schemas.products import Product, ProductCreate

router = APIRouter(prefix="/products", tags=["Products"])

products: list[dict] = [{"id": 1, "Title": "Orange"}, {"id": 2, "Title": "Orakapple"}, {"id": 3, "Title": "Apple"}]

# get all products or a certain amount of products, use of query parameters here
@router.get("/")
def get_products(n: int = None):
    return products[:n]

# get by id
@router.get("/{id}", response_model = Product)
def get_by_id(id: int):
    for product in products:
        if product["id"] == id:
            return product
    raise HTTPException(status_code=404, detail="product not found")


# create a product
@router.post("/", response_model = Product)
def create_product(payload: ProductCreate):
    new_id = max([product["id"] for product in products]) + 1
    new_data = payload.model_dump()
    new_product = {"id": new_id, **new_data}
    products.append(new_product)
    return {"created product": new_product}



# del a product
@router.delete("/{id}, response_model = Product")
def del_product(id: int):
    for product in products:
            if product["id"] == id:
                products.remove(product)
                return {"deleted product": product}
    raise HTTPException(status_code=404, detail="product not found")