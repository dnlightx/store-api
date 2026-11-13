from fastapi import HTTPException, Request
from redis.exceptions import RedisError
from app.db.redis import redis_client
import logging
import time

logger = logging.getLogger(__name__)

async def rate_limit_products(request: Request):  
    if request.client:
        client_ip = request.client.host 
    else:
        "unknown"

    window = int(time.time()) // 60 # calendar window to min
    key = f"storeapi:ratelimit:products:{client_ip}:{window}"

    limit = 5
    rem_time = 60 - (int(time.time()) % 60) # min % 60 gives the consumed time in seconds
    
    try:
        async with redis_client.pipeline(transaction=True) as pipe:
            pipe.incr(key)
            pipe.expire(key, 120)
            count, _ = await pipe.execute()
                  
    except RedisError:
        logger.warning("limiter unavailable") 
        return

    if count > limit:
        raise HTTPException(status_code=429, detail=f"Too many requests, retry after: {rem_time}")
