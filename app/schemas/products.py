from pydantic import BaseModel, Field

class ProductBase(BaseModel):
    id: int
    title: str 
    price: int
    
class ProductCreate(BaseModel):
    title: str = Field(...) # required field
    price: int = Field(...)
    
class InventoryCreate(BaseModel):
    product_id: int
    stock: int 
    
class OrderItemCreate(BaseModel):
    product_id: int
    quantity: int = Field(gt=0) # order quantites must be strictly greater than 0, cant order 0 or negative

class OrderCreate(BaseModel):
    items: list[OrderItemCreate] = Field(min_length=1) # at least 1 item in the order, can't have an order of 0 items