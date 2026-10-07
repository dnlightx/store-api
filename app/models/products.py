from sqlalchemy.orm import Mapped, mapped_column
from app.db.database import Base

class Product(Base): # make sure we pass in base from db so we can eventually create our tables with metadata.create_all(engine)
    __tablename__ = "products"
    
    id: Mapped[int] = mapped_column(primary_key=True) # now our db will auto prevent duplicate ids and auto increment id
    Title: Mapped[str]
    price: Mapped[int] 