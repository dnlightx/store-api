from fastapi import APIRouter, HTTPException, Depends
from sqlalchemy import select
from app.schemas.users import UserCreate, UserResponse, UserLogin
from app.models.users import User
from app.db.database import get_db
from app.auth.security import hash_password, verify_password, create_access_token
from app.auth.dependencies import get_current_user, require_admin

router = APIRouter(prefix="/users", tags=["User"])

# @router.get("/")
# async def get_users(db = Depends(get_db)):
#     stmt = select(User)
#     user = await db.scalars(stmt)
#     all_users = user.all()
#     return all_users

# @router.get("/{id}")
# async def get_users(id : int, db = Depends(get_db)):
#     user = await db.get(User, id)
#     if user is None:
#         raise HTTPException(status_code=404, detail="User not found")
#     return user

@router.post("/")
async def create_user(payload: UserCreate, db = Depends(get_db)):
    new_user = User(name = payload.name, email = payload.email, hashed_password = hash_password(payload.password)) # we don't dump the whole payload anymore since we dont want to commit the users password to the db
    db.add(new_user)
    await db.commit()
    await db.refresh(new_user)
    return new_user

# @router.delete("/{id}")
# async def delete_user(id: int, db = Depends(get_db)):
#     user = await db.get(User, id)
#     if user is None:
#         raise HTTPException(status_code=404, detail="User not found")
#     db.delete(user)
#     await db.commit()
#     await db.refresh(user)
#     return {"Deleted user": user}

async def check_email(email: str, db = Depends(get_db)) -> bool:
    stmt = select(User).where(User.email == email)
    user = await db.scalars(stmt)
    if user.first(): # must add .first(), unless it's a scalar result which is just a result object
        return True
    else:
        return False
    
@router.post("/register/")
async def register(payload: UserCreate, db = Depends(get_db)):
    email_exists = await check_email(payload.email, db) # await the async function
    if email_exists:
        return "email already exists"
    else:
        new_user = User(name = payload.name, email = payload.email, hashed_password = hash_password(payload.password))
        db.add(new_user)
        await db.commit()
        await db.refresh(new_user)
        return f"registered : {new_user}"
    
@router.post("/login/")
async def login(payload: UserLogin, db = Depends(get_db)):
    stmt = select(User).where(User.email == payload.email)
    result = await db.scalars(stmt)
    user = result.first()
    if user: 
        password_match = verify_password(payload.password, user.hashed_password) # actually get the hashed password for that useremail
        if password_match:
            access_token = create_access_token({"uid": str(user.id)})
            return {"access token": access_token,
                    "token type": "bearer"}
        else:
            raise HTTPException(status_code=401, detail="incorrect credentials")
    else:
        return "email doesnt exist. create an account"

@router.get("/me")
def get_user(current_user = Depends(get_current_user)):
    return current_user


@router.delete("/{id}")
async def delete_user(id: int, admin = Depends(require_admin), db = Depends(get_db)):
    user = await db.get(User, id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    
    await db.delete(user)
    await db.commit()
    await db.refresh(user)