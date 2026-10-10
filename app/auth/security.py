import jwt
from datetime import datetime, timezone, timedelta
from passlib.context import CryptContext
from dotenv import load_dotenv
import os

load_dotenv()
SECRET_KEY = os.getenv("SECRET_KEY")
ALGORITHM = os.getenv("ALGORITHM")
ACCESS_TOKEN_EXPIRE_MINUTES = os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES")

pwd_context = CryptContext(schemes = ["bcrypt"])

# hashing
def hash_password(plain: str):
    return pwd_context.hash(plain)
    
def verify_password(plain: str, hashed: str):
    return pwd_context.verify(plain, hashed) # verify plain against hash    

# jwt
def create_access_token(payload: dict):
    to_encode = payload.copy()
    expire = datetime.now(timezone.utc) + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, SECRET_KEY, ALGORITHM) # returns the token

def decode_access_token(token: str): # returns the payload, get the dict back from str token
    return jwt.decode(token, SECRET_KEY, [ALGORITHM]) # jwt expects list of algorithm for decoding
