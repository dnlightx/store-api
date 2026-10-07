from fastapi import APIRouter, HTTPException, Depends
from sqlalchemy import select
from app.schemas.users import UserCreate, UserResponse
from app.models.users import User
from app.db.database import get_db

router = APIRouter(prefix="/users", tags=["User"])

@router.get("/")
async def get_users(db = Depends(get_db)):
    stmt = select(User)
    user = await db.scalars(stmt)
    all_users = user.all()
    return all_users

@router.get("/{id}")
async def get_users(id : int, db = Depends(get_db)):
    user = await db.get(User, id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    return user

@router.post("/")
async def create_user(payload: UserCreate, db = Depends(get_db)):
    data = payload.model_dump()
    new_user = User(**data)
    db.add(new_user)
    await db.commit()
    await db.refresh(new_user)
    return new_user

@router.delete("/{id}")
async def delete_user(id: int, db = Depends(get_db)):
    user = await db.get(User, id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    db.delete(user)
    await db.commit()
    await db.refresh(user)
    return {"Deleted user": user}

# TODO
# add register and login, auth, jwt, dependencies