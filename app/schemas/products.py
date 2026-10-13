from pydantic import BaseModel, Field

class ProductBase(BaseModel):
    id: int
    title: str 
    price: int
    
class ProductCreate(BaseModel):
    title: str = Field(...) # required field
    price: int = Field(...)
    
class InventoryCreate(BaseModel):
    product_id: int = Field(...)
    stock: int = Field(...)