import json
import logging
from redis.exceptions import RedisError
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.redis import redis_client
from app.models.products import Product

logger = logging.getLogger(__name__)

EXP = 60


async def get_product_cache(product_id: int, db: AsyncSession):
    key = f"storeapi:product:{product_id}"

    try:
        cached = await redis_client.get(key)
        if cached is not None:
            return json.loads(cached) # Redis stores JSON as a string, we conv back to dict

    except RedisError:
        logger.warning("redis error, getting from postgres")

    # we reach here only after a cache miss or an error, so we just get from postgres and then cache
    product = await db.get(Product, product_id)

    if product is None:
        return None

    # product details
    data = {"id": product.id, "title": product.title, "price": product.price}

    try:
        await redis_client.set(key, json.dumps(data), ex=EXP) # key, data, exp. dict -> json. 

    except RedisError:
        logger.warning(f"couldnt cache product {product_id}")

    return data


async def invalidate_cache(product_id: int): # function for product upd or del, to make sure the old key doesnt conflict with the updated version of the product
    key = f"storeapi:product:{product_id}"

    try:
        await redis_client.delete(key)

    except RedisError:
        logger.warning(f"couldnt invalidate cache for product {product_id}")
