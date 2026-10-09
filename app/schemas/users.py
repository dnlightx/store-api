from pydantic import BaseModel, Field

class UserCreate(BaseModel):
    name: str
    email: str 
    password: str
    
class UserLogin(BaseModel):
    email: str 
    password: str 
    
class UserResponse(BaseModel):
    name: str
    id: int
    email: str 
    role: str = Field(default="customer")