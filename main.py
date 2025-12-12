from datetime import datetime
from typing import List, Optional

from fastapi import Depends, FastAPI, HTTPException, Query, status
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from jose import JWTError, jwt
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_db
from models import Post, User
from auth import (
    SECRET_KEY,
    ALGORITHM,
    create_access_token,
    hash_password,
    verify_password,
)

app = FastAPI(title="Server Apps Labs")

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")


# ---------- DTO ----------

class PostCreateDto(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    text: str = Field(min_length=1, max_length=10_000)


class PostUpdateDto(BaseModel):
    title: Optional[str] = Field(default=None, min_length=1, max_length=200)
    text: Optional[str] = Field(default=None, min_length=1, max_length=10_000)


class PostOutDto(BaseModel):
    id: int
    title: str
    text: str
    created_at: datetime

    class Config:
        from_attributes = True


class UserOutDto(BaseModel):
    id: int
    username: str

    class Config:
        from_attributes = True


# ---------- AUTH HELPERS ----------

async def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: AsyncSession = Depends(get_db),
) -> User:
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        user_id = payload.get("sub")
        if user_id is None:
            raise HTTPException(status_code=401, detail="Invalid token")
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid token")

    res = await db.execute(select(User).where(User.id == int(user_id)))
    user = res.scalar_one_or_none()
    if user is None:
        raise HTTPException(status_code=401, detail="User not found")
    return user


# ---------- AUTH ----------

@app.post("/auth/register", tags=["auth"])
async def register(username: str, password: str, db: AsyncSession = Depends(get_db)):
    res = await db.execute(select(User).where(User.username == username))
    if res.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="User already exists")

    user = User(username=username, password_hash=hash_password(password))
    db.add(user)
    await db.commit()
    return {"message": "User registered"}


@app.post("/auth/login", tags=["auth"])
async def login(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(select(User).where(User.username == form_data.username))
    user = res.scalar_one_or_none()

    if not user or not verify_password(form_data.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid credentials")

    token = create_access_token({"sub": str(user.id)})
    return {"access_token": token, "token_type": "bearer"}


@app.get("/me", response_model=UserOutDto, tags=["auth"])
async def me(current_user: User = Depends(get_current_user)):
    return current_user


# ---------- POSTS ----------

@app.get("/posts", response_model=List[PostOutDto], tags=["posts"])
async def list_posts(
    db: AsyncSession = Depends(get_db),
    limit: int = Query(10, ge=1, le=100),
    offset: int = Query(0, ge=0),
):
    res = await db.execute(select(Post).limit(limit).offset(offset))
    return res.scalars().all()


@app.post("/posts", response_model=PostOutDto, status_code=201, tags=["posts"])
async def create_post(
    dto: PostCreateDto,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    post = Post(title=dto.title, text=dto.text)
    db.add(post)
    await db.commit()
    await db.refresh(post)
    return post
