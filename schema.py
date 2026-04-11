from pydantic import BaseModel, EmailStr
from typing import Optional
from datetime import datetime


class PostCreate(BaseModel):
    title: str
    content: str


class PostResponse(PostCreate):
    id: int
    created_at: datetime


class PostUpdate(BaseModel):
    title: Optional[str] = None
    content: Optional[str] = None


class AuthSignup(BaseModel):
    email: EmailStr
    password: str


class AuthLogin(BaseModel):
    email: EmailStr
    password: str


class CommentCreate(BaseModel):
    post_id: int
    content: str


class CommentUpdate(BaseModel):
    content: Optional[str] = None
