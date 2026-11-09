from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy import ForeignKey, BigInteger, Index
from app.db.database import Base

class Product(Base): # make sure we pass in base from db so we can eventually create our tables with metadata.create_all(engine)
    __tablename__ = "products"
    
    __table_args__ = (Index("ix_products_price_id", "price", "id"),) # adding indexing 
    
    id: Mapped[int] = mapped_column(primary_key=True) # now our db will auto prevent duplicate ids and auto increment id
    title: Mapped[str]
    price: Mapped[int] 
    

class Inventory(Base):
    __tablename__ = "inventory"
    
    id: Mapped[int] = mapped_column(primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), unique=True) # saying that a product cannot have multiple inventories
    stock: Mapped[int] = mapped_column(default=0)
    
    
class Order(Base):
    __tablename__ = "orders"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id")) # tieing an order or multiple orders to a user
    total_amount: Mapped[float] = mapped_column(default=0)
    status: Mapped[str] = mapped_column(default="pending")
    items: Mapped[list["OrderItem"]] = relationship(back_populates = "order")
    
class OrderItem(Base):
    __tablename__ = "order_items"
    
    id: Mapped[int] = mapped_column(primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id")) # saying what product is this orderitem
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id")) # what order is this orderitem part of
    quantity: Mapped[int] = mapped_column(default=1) # least you can order is 1
    price: Mapped[float]
    order: Mapped["Order"] = relationship(back_populates="items")


class Payment(Base):
    __tablename__ = "payments"
    
    id: Mapped[int] = mapped_column(primary_key= True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id"))
    reference: Mapped[str]  = mapped_column(unique=True) # need a reference field to know the actual payment attempt, as payments for the same id can be retried
    amount = mapped_column(BigInteger, nullable=False) # amount should be stored as int of smallest denomination, instead of float. foreign key says we must reference the value in the other table. and the column must be a unique/primary key field
    status: Mapped[str] = mapped_column(default="initiating") # default to initiating
    authorization_url: Mapped[str | None] = mapped_column(nullable=True) # in the case when the url doesnt exist yet