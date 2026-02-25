import os
import uuid
from datetime import datetime, timezone
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

posts_store: dict[str, dict] = {}
USER_SERVICE_URL = os.getenv("USER_SERVICE_URL", "http://user-service:8081")


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        import asyncpg
        dsn = os.getenv("DATABASE_URL")
        if dsn:
            app.state.pool = await asyncpg.create_pool(dsn)
            await app.state.pool.execute("""
                CREATE TABLE IF NOT EXISTS posts (
                    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
                    user_id VARCHAR(100) NOT NULL,
                    content TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT NOW()
                )
            """)
        else:
            app.state.pool = None
    except Exception:
        app.state.pool = None
    yield
    if hasattr(app.state, "pool") and app.state.pool:
        await app.state.pool.close()


app = FastAPI(title="Post Service", lifespan=lifespan)


class PostCreate(BaseModel):
    user_id: str
    content: str


class Post(BaseModel):
    id: str
    user_id: str
    content: str
    created_at: str


@app.get("/health")
async def health():
    return {"status": "ok", "service": "post-service"}


@app.get("/posts", response_model=list[Post])
async def list_posts(user_id: str | None = None):
    pool = getattr(app.state, "pool", None)
    if pool:
        if user_id:
            rows = await pool.fetch(
                "SELECT id, user_id, content, created_at FROM posts WHERE user_id=$1 ORDER BY created_at DESC LIMIT 100",
                user_id,
            )
        else:
            rows = await pool.fetch(
                "SELECT id, user_id, content, created_at FROM posts ORDER BY created_at DESC LIMIT 100"
            )
        return [
            Post(id=str(r["id"]), user_id=r["user_id"], content=r["content"], created_at=str(r["created_at"]))
            for r in rows
        ]

    results = list(posts_store.values())
    if user_id:
        results = [p for p in results if p["user_id"] == user_id]
    return sorted(results, key=lambda x: x["created_at"], reverse=True)[:100]


@app.post("/posts", response_model=Post, status_code=201)
async def create_post(body: PostCreate):
    pool = getattr(app.state, "pool", None)
    if pool:
        row = await pool.fetchrow(
            "INSERT INTO posts (user_id, content) VALUES ($1, $2) RETURNING id, user_id, content, created_at",
            body.user_id, body.content,
        )
        return Post(id=str(row["id"]), user_id=row["user_id"], content=row["content"], created_at=str(row["created_at"]))

    post_id = str(uuid.uuid4())
    post = {
        "id": post_id,
        "user_id": body.user_id,
        "content": body.content,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    posts_store[post_id] = post
    return post


@app.get("/posts/{post_id}", response_model=Post)
async def get_post(post_id: str):
    pool = getattr(app.state, "pool", None)
    if pool:
        row = await pool.fetchrow("SELECT id, user_id, content, created_at FROM posts WHERE id=$1", uuid.UUID(post_id))
        if row:
            return Post(id=str(row["id"]), user_id=row["user_id"], content=row["content"], created_at=str(row["created_at"]))
        raise HTTPException(status_code=404, detail="not found")

    post = posts_store.get(post_id)
    if not post:
        raise HTTPException(status_code=404, detail="not found")
    return post
