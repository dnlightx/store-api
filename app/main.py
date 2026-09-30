from fastapi import FastAPI
from app.api.products import router as product_router

app = FastAPI()

app.include_router(product_router)

@app.get("/")
def test():
    return "start of something great"