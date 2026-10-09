from sqlalchemy.orm import mapped_column, Mapped
from app.db.database import Base

class User(Base):
    __tablename__ = "users"
    
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str]
    email: Mapped[str] = mapped_column(unique=True)
    role: Mapped[str] = mapped_column(default="customer")
    hashed_password: Mapped[str] 
    # # add jwt soon
    
