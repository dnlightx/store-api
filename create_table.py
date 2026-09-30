from app.db.database import Base, engine
from app.models.products import Product

Base.metadata.create_all(engine)