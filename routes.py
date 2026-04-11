from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from config import supabase
from schema import (
    AuthLogin,
    AuthSignup,
    CommentCreate,
    CommentUpdate,
    PostCreate,
    PostUpdate,
)

router = APIRouter(tags=["routes"])
security = HTTPBearer()
POSTS_TABLE = "posts"
COMMENTS_TABLE = "comments"


def _get_user_from_token(token: str):
    user_response = supabase.auth.get_user(token)
    user = getattr(user_response, "user", None)

    if not user:
        raise HTTPException(status_code=401, detail="Invalid or expired token")

    return user


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
):
    return _get_user_from_token(credentials.credentials)


@router.post("/auth/signup", status_code=status.HTTP_201_CREATED)
def signup(payload: AuthSignup):
    response = supabase.auth.sign_up(
        {
            "email": payload.email,
            "password": payload.password,
        }
    )

    user = getattr(response, "user", None)
    session = getattr(response, "session", None)

    if not user:
        raise HTTPException(status_code=400, detail="Unable to sign up user")

    return {
        "user": {"id": user.id, "email": user.email},
        "access_token": session.access_token if session else None,
        "refresh_token": session.refresh_token if session else None,
    }


@router.post("/auth/login")
def login(payload: AuthLogin):
    response = supabase.auth.sign_in_with_password(
        {
            "email": payload.email,
            "password": payload.password,
        }
    )

    user = getattr(response, "user", None)
    session = getattr(response, "session", None)

    if not user or not session:
        raise HTTPException(status_code=401, detail="Invalid login credentials")

    return {
        "user": {"id": user.id, "email": user.email},
        "access_token": session.access_token,
        "refresh_token": session.refresh_token,
    }


@router.get("/auth/me")
def me(current_user=Depends(get_current_user)):
    return {
        "id": current_user.id,
        "email": current_user.email,
    }


@router.post("/create", status_code=status.HTTP_201_CREATED)
def create_post(post: PostCreate, current_user=Depends(get_current_user)):
    payload = post.model_dump()
    payload["user_id"] = current_user.id

    response = supabase.table(POSTS_TABLE).insert(payload).execute()

    if not response.data:
        raise HTTPException(status_code=500, detail="Failed to create post")

    return response.data[0]


@router.get("/posts")
def get_posts():
    response = supabase.table(POSTS_TABLE).select("*").order("id", desc=True).execute()
    return response.data


@router.get("/posts/{id}")
def get_post(id: int):
    response = supabase.table(POSTS_TABLE).select("*").eq("id", id).limit(1).execute()

    if not response.data:
        raise HTTPException(status_code=404, detail="Post not found")

    return response.data[0]


@router.patch("/posts/{id}")
def update_post(id: int, post: PostUpdate, current_user=Depends(get_current_user)):
    data = post.model_dump(exclude_unset=True)

    if not data:
        raise HTTPException(status_code=400, detail="No fields provided for update")

    post_response = supabase.table(POSTS_TABLE).select("user_id").eq("id", id).limit(1).execute()
    if not post_response.data:
        raise HTTPException(status_code=404, detail="Post not found")

    if post_response.data[0].get("user_id") != current_user.id:
        raise HTTPException(status_code=403, detail="Not allowed to edit this post")

    response = supabase.table(POSTS_TABLE).update(data).eq("id", id).execute()

    if not response.data:
        raise HTTPException(status_code=404, detail="Post not found")

    return response.data[0]


@router.delete("/posts/{id}")
def delete_post(id: int, current_user=Depends(get_current_user)):
    post_response = supabase.table(POSTS_TABLE).select("user_id").eq("id", id).limit(1).execute()
    if not post_response.data:
        raise HTTPException(status_code=404, detail="Post not found")

    if post_response.data[0].get("user_id") != current_user.id:
        raise HTTPException(status_code=403, detail="Not allowed to delete this post")

    response = supabase.table(POSTS_TABLE).delete().eq("id", id).execute()

    if not response.data:
        raise HTTPException(status_code=404, detail="Post not found")

    return {"message": "Post deleted", "post": response.data[0]}


@router.post("/comments", status_code=status.HTTP_201_CREATED)
def create_comment(comment: CommentCreate, current_user=Depends(get_current_user)):
    post_exists = supabase.table(POSTS_TABLE).select("id").eq("id", comment.post_id).limit(1).execute()
    if not post_exists.data:
        raise HTTPException(status_code=404, detail="Post not found")

    payload = comment.model_dump()
    payload["user_id"] = current_user.id

    response = supabase.table(COMMENTS_TABLE).insert(payload).execute()

    if not response.data:
        raise HTTPException(status_code=500, detail="Failed to create comment")

    return response.data[0]


@router.get("/posts/{id}/comments")
def get_comments_for_post(id: int):
    response = (
        supabase.table(COMMENTS_TABLE)
        .select("*")
        .eq("post_id", id)
        .order("id", desc=True)
        .execute()
    )
    return response.data


@router.patch("/comments/{comment_id}")
def update_comment(
    comment_id: int,
    comment: CommentUpdate,
    current_user=Depends(get_current_user),
):
    data = comment.model_dump(exclude_unset=True)

    if not data:
        raise HTTPException(status_code=400, detail="No fields provided for update")

    existing = (
        supabase.table(COMMENTS_TABLE).select("user_id").eq("id", comment_id).limit(1).execute()
    )
    if not existing.data:
        raise HTTPException(status_code=404, detail="Comment not found")

    if existing.data[0].get("user_id") != current_user.id:
        raise HTTPException(status_code=403, detail="Not allowed to edit this comment")

    response = supabase.table(COMMENTS_TABLE).update(data).eq("id", comment_id).execute()

    if not response.data:
        raise HTTPException(status_code=404, detail="Comment not found")

    return response.data[0]


@router.delete("/comments/{comment_id}")
def delete_comment(comment_id: int, current_user=Depends(get_current_user)):
    existing = (
        supabase.table(COMMENTS_TABLE).select("user_id").eq("id", comment_id).limit(1).execute()
    )
    if not existing.data:
        raise HTTPException(status_code=404, detail="Comment not found")

    if existing.data[0].get("user_id") != current_user.id:
        raise HTTPException(status_code=403, detail="Not allowed to delete this comment")

    response = supabase.table(COMMENTS_TABLE).delete().eq("id", comment_id).execute()

    if not response.data:
        raise HTTPException(status_code=404, detail="Comment not found")

    return {"message": "Comment deleted", "comment": response.data[0]}
