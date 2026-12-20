    """FastAPI entrypoint for the AI-Powered Customer Support Assistant."""

from collections import defaultdict, deque
from contextlib import asynccontextmanager
import time

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import get_settings
from app.database import Base, SessionLocal, engine, ensure_pgvector_extension
from app.routers import admin, auth, chat, knowledge, tickets
from app.utils.logger import get_logger

settings = get_settings()
logger = get_logger(__name__)

# Simple in-memory sliding window rate limiter per client IP
_REQUEST_TIMESTAMPS: dict[str, deque[float]] = defaultdict(deque)


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Initialize pgvector and tables on startup when using a local/dev database."""
    logger.info("Starting %s in %s mode", settings.app_name, settings.app_env)
    try:
        with SessionLocal() as db:
            ensure_pgvector_extension(db)
        Base.metadata.create_all(bind=engine)
    except Exception as exc:
        logger.warning("Startup DB check deferred (run Alembic migrations): %s", exc)
    yield


app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    description="Production-oriented AI Customer Support Assistant with Gemini, RAG (pgvector), RBAC, and Ticket Management.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def rate_limit_middleware(request: Request, call_next):
    """Protect API endpoints from burst abuse."""
    client_ip = request.client.host if request.client else "unknown"
    now = time.time()
    window = _REQUEST_TIMESTAMPS[client_ip]

    while window and now - window[0] > 60.0:
        window.popleft()

    if len(window) >= settings.rate_limit_per_minute:
        return JSONResponse(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            content={"detail": "Rate limit exceeded. Please wait before retrying."},
        )

    window.append(now)
    return await call_next(request)


@app.get("/health", tags=["Health"])
def health_check() -> dict[str, str]:
    """Health check endpoint."""
    return {"status": "ok", "model": settings.gemini_model}


app.include_router(auth.router, prefix=settings.api_prefix)
app.include_router(chat.router, prefix=settings.api_prefix)
app.include_router(tickets.router, prefix=settings.api_prefix)
app.include_router(knowledge.router, prefix=settings.api_prefix)
app.include_router(admin.router, prefix=settings.api_prefix)
