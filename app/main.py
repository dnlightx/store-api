from fastapi import FastAPI
from app.api.products import router as product_router
from app.api.users import router as user_router
from app.api.webhooks import router as webhook_router

app = FastAPI()

app.include_router(product_router)
app.include_router(user_router)
app.include_router(webhook_router)


@app.get("/")
def ping():
    return "active"