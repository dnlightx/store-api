from fastapi import Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer
from app.auth.security import decode_access_token
from app.db.database import get_db
from app.models.users import User

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/users/login/")

async def get_current_user(token: str = Depends(oauth2_scheme), db = Depends(get_db)):
    try:
        data = decode_access_token(token)
    except Exception:
        raise HTTPException(status_code=401, detail="invalid token")
    
    if data.get("uid") is not None: # .get(key) is better than [key] because this crashes on key error
        user = await db.get(User, int(data["uid"]))
        if user is None:
            raise HTTPException(status_code=401, detail="user doesnt exit") # incase user doesnt exist
        return user
    else:
        raise HTTPException(status_code=401, detail="id doesnt exist")