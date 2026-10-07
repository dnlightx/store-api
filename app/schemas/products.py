from pydantic import BaseModel, Field

class ProductBase(BaseModel):
    id: int
    Title: str 
    price: int
    
class ProductCreate(BaseModel):
    Title: str = Field(...) # required field
    price: int = Field(...)