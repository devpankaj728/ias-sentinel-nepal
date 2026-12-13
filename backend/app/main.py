"""FastAPI application entrypoint for IAS Sentinel Nepal."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import router as api_router
from app.core.config import settings
from app.db.migrations import ensure_schema_upgrades
from app.db.seed import seed_reference_data
from app.db.session import Base, SessionLocal, engine
import app.models  # noqa: F401  # Ensure all ORM models are registered on Base.metadata


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Initialize database schema, safe upgrades, and factual reference seed data on startup."""
    Base.metadata.create_all(bind=engine)
    ensure_schema_upgrades(engine)
    db = SessionLocal()
    try:
        seed_reference_data(db)
    finally:
        db.close()
    yield


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description=(
        "AI-powered environmental monitoring platform investigating how climate change "
        "may influence invasive alien plant habitat suitability in Nepal."
    ),
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount primary endpoints at /api (per Phase 1 spec) and keep /api/v1 alias
app.include_router(api_router, prefix="/api")
app.include_router(api_router, prefix=settings.api_v1_prefix, include_in_schema=False)


@app.get("/", tags=["Root"])
def read_root() -> dict[str, str]:
    """Root service metadata."""
    return {
        "service": settings.app_name,
        "version": settings.app_version,
        "docs_url": "/docs",
        "api_prefix": "/api",
    }
