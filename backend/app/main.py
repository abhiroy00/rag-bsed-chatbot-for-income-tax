import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from .config import get_settings
from .db import Base, engine
from .api import admin, auth, chat, documents, explorer, tax

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")


@asynccontextmanager
async def lifespan(app: FastAPI):
    s = get_settings()
    if s.app_env == "production" and s.jwt_secret == "CHANGE-ME-IN-PRODUCTION":
        raise RuntimeError("Refusing to start in production with the default JWT secret")
    if s.app_env != "production":
        Base.metadata.create_all(engine)  # production uses Alembic migrations
    if s.app_env != "test":
        import asyncio
        from .deps import get_store
        from .rag.embeddings import get_embedder

        # Initialize Chroma and the model before concurrent requests can reach the lazy singletons.
        await asyncio.to_thread(get_store)
        await asyncio.to_thread(get_embedder)
    yield


app = FastAPI(title="Income Tax AI Research Assistant – India", version="0.1.0", lifespan=lifespan)
s = get_settings()
app.add_middleware(CORSMiddleware, allow_origins=[o.strip() for o in s.cors_origins.split(",")],
                   allow_credentials=True, allow_methods=["GET", "POST", "PATCH"], allow_headers=["Authorization", "Content-Type"])


@app.middleware("http")
async def security_headers(request, call_next):
    resp = await call_next(request)
    resp.headers.update({"X-Content-Type-Options": "nosniff", "X-Frame-Options": "DENY",
                         "Referrer-Policy": "no-referrer", "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'"})
    return resp


for r in (auth.router, chat.router, documents.router, explorer.router, tax.router, admin.router):
    app.include_router(r)


@app.get("/health")
def health():
    return {"status": "ok"}
