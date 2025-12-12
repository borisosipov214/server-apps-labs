from datetime import datetime
from typing import List, Optional

from fastapi import FastAPI, HTTPException, Query, status
from pydantic import BaseModel, Field

app = FastAPI(title="Server Apps Labs")

# ====== DTO (Pydantic) ======

class PostCreateDto(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    text: str = Field(min_length=1, max_length=10_000)

class PostUpdateDto(BaseModel):
    title: Optional[str] = Field(default=None, min_length=1, max_length=200)
    text: Optional[str] = Field(default=None, min_length=1, max_length=10_000)

class PostFullDto(BaseModel):
    id: int
    title: str
    text: str
    created_at: datetime

# ====== "База" в памяти ======

posts: List[PostFullDto] = []
next_id = 1

# ====== Лаба 1 ======

@app.get("/", tags=["base"], summary="Главная страница")
def root():
    return {"message": "Hello, FastAPI"}

@app.get("/about", tags=["base"], summary="О приложении")
def about():
    return {"about": "Lab 1 + Lab 2"}

# ====== Лаба 2: CRUD Posts ======

@app.get(
    "/posts",
    response_model=List[PostFullDto],
    tags=["posts"],
    summary="Получить список постов",
)
def list_posts(
    limit: int = Query(10, ge=1, le=100, description="Сколько вернуть"),
    offset: int = Query(0, ge=0, description="Сколько пропустить"),
):
    return posts[offset : offset + limit]


@app.get(
    "/posts/{post_id}",
    response_model=PostFullDto,
    tags=["posts"],
    summary="Получить пост по id",
)
def get_post(post_id: int):
    for p in posts:
        if p.id == post_id:
            return p
    raise HTTPException(status_code=404, detail="Post not found")


@app.post(
    "/posts",
    response_model=PostFullDto,
    status_code=status.HTTP_201_CREATED,
    tags=["posts"],
    summary="Создать пост",
)
def create_post(dto: PostCreateDto):
    global next_id
    post = PostFullDto(
        id=next_id,
        title=dto.title,
        text=dto.text,
        created_at=datetime.utcnow(),
    )
    posts.append(post)
    next_id += 1
    return post


@app.put(
    "/posts/{post_id}",
    response_model=PostFullDto,
    tags=["posts"],
    summary="Обновить пост",
)
def update_post(post_id: int, dto: PostUpdateDto):
    for i, p in enumerate(posts):
        if p.id == post_id:
            updated = PostFullDto(
                id=p.id,
                title=dto.title if dto.title is not None else p.title,
                text=dto.text if dto.text is not None else p.text,
                created_at=p.created_at,
            )
            posts[i] = updated
            return updated
    raise HTTPException(status_code=404, detail="Post not found")


@app.delete(
    "/posts/{post_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["posts"],
    summary="Удалить пост",
)
def delete_post(post_id: int):
    for i, p in enumerate(posts):
        if p.id == post_id:
            posts.pop(i)
            return
    raise HTTPException(status_code=404, detail="Post not found")
