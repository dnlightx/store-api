from passlib.context import CryptContext

pwd_context = CryptContext(schemes = ["bcrypt"])

def hash_password(plain: str):
    return pwd_context.hash(plain)
    
def verify_password(plain: str, hashed: str):
    return pwd_context.verify(plain, hashed) # verify plain against hash    
