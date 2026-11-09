
import os

from dotenv import load_dotenv
from redis.asyncio import Redis
load_dotenv()

url = os.environ["REDIS_URL"]

redis_client = Redis.from_url(url)
