from pydantic import BaseModel, Field

class Product(BaseModel):
    id: int
    Title: str 
    
class ProductCreate(BaseModel):
    Title: str = Field(...) # required field