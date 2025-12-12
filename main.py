from datetime import datetime, timedelta
from pathlib import Path
from typing import List

from fastapi import (
    Depends,
    FastAPI,
    HTTPException,
    status,
    BackgroundTasks,
)
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from jose import JWTError, jwt
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_db
from models import User, Post
from auth import (
    SECRET_KEY,
    ALGORITHM,
    create_access_token,
    hash_password,
    verify_password,
)
from settings import app_settings
from repositories.smtp_repository import SMTPRepository
from repositories.static_files_repository import StaticFilesRepository
from enums.email_subject_enum import EmailSubjectEnum
from enums.static_file_name_enum import StaticFileNameEnum


app = FastAPI(title="Server Apps Labs")

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")


# ===== DTO =====

class UserOutDto(BaseModel):
    id: int
    username: str
    email: str

    class Config:
        from_attributes = True


class PostCreateDto(BaseModel):
    title: str
    text: str


class PostOutDto(BaseModel):
    id: int
    title: str
    text: str

    class Config:
        from_attributes = True


class LoginResponseDto(BaseModel):
    access_token: str
    token_type: str
    username: str
    email: str


# ===== AUTH UTILS =====

async def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: AsyncSession = Depends(get_db),
) -> User:
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        user_id: str | None = payload.get("sub")
        if user_id is None:
            raise HTTPException(status_code=401, detail="Invalid token")
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid token")

    res = await db.execute(select(User).where(User.id == int(user_id)))
    user = res.scalar_one_or_none()

    if not user:
        raise HTTPException(status_code=401, detail="User not found")

    return user


# ===== AUTH =====

@app.post("/auth/register", tags=["auth"])
async def register(
    username: str,
    email: str,
    password: str,
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(
        select(User).where((User.username == username) | (User.email == email))
    )
    if res.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="User already exists")

    user = User(
        username=username,
        email=email,
        password_hash=hash_password(password),
    )
    db.add(user)
    await db.commit()

    return {"message": "User registered"}


@app.post("/auth/login", response_model=LoginResponseDto, tags=["auth"])
async def login(
    background_tasks: BackgroundTasks,
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(select(User).where(User.username == form_data.username))
    user = res.scalar_one_or_none()

    if not user or not verify_password(form_data.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid credentials")

    token = create_access_token({"sub": str(user.id)})

    # ===== BACKGROUND EMAIL =====
    if app_settings.IS_NEED_SEND_EMAIL:
        smtp_repo = SMTPRepository(
            host=app_settings.SMTP_HOST,
            port=app_settings.SMTP_PORT,
            user=app_settings.SMTP_USER,
            password=app_settings.SMTP_PASSWORD,
        )
        static_repo = StaticFilesRepository(base_dir=Path("static"))

        async def send_success_login_email():
            template = await static_repo.read_text(
                StaticFileNameEnum.SUCCESS_LOGIN_TEMPLATE.value
            )
            html = template.format(username=user.username)
            await smtp_repo.send_email(
                to_email=user.email,
                subject=EmailSubjectEnum.SUCCESS_LOGIN_SUBJECT.value,
                html_body=html,
            )

        background_tasks.add_task(send_success_login_email)

    return {
        "access_token": token,
        "token_type": "bearer",
        "username": user.username,
        "email": user.email,
    }


@app.get("/me", response_model=UserOutDto, tags=["auth"])
async def me(current_user: User = Depends(get_current_user)):
    return current_user


# ===== POSTS =====

@app.get("/posts", response_model=List[PostOutDto], tags=["posts"])
async def list_posts(db: AsyncSession = Depends(get_db)):
    res = await db.execute(select(Post))
    return res.scalars().all()


@app.post(
    "/posts",
    response_model=PostOutDto,
    status_code=status.HTTP_201_CREATED,
    tags=["posts"],
)
async def create_post(
    post: PostCreateDto,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    new_post = Post(title=post.title, text=post.text)
    db.add(new_post)
    await db.commit()
    await db.refresh(new_post)
    return new_post
