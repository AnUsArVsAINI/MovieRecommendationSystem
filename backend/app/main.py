"""
FastAPI application entry point.

Configures CORS, registers routers, and uses the lifespan event to
pre-build all in-memory models at startup so the first request is fast.
"""

import logging
from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.database import create_tables, run_migrations, SessionLocal
from app.routers import movies, users
from app.schemas import HealthResponse
from app.services import content_based, collaborative, search as search_service
from app.models import Movie, Rating

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """
    Application lifespan handler.

    On startup:
        - Creates database tables if they don't exist.
        - Builds the TF-IDF content model.
        - Builds the collaborative KNN model.
        - Builds the fuzzy search index.

    On shutdown:
        - No-op (SQLAlchemy engine closes connections automatically).
    """
    logger.info("Starting Movie Recommendation Engine...")
    create_tables()
    run_migrations()

    db = SessionLocal()
    try:
        content_based.build_content_model(db)
        collaborative.build_collab_model(db)
        search_service.build_search_index(db)
        logger.info("All recommendation models loaded successfully.")
    except Exception as exc:
        logger.error("Model initialization error: %s", exc)
        # App still starts — endpoints will return 503 if models are empty
    finally:
        db.close()

    yield

    logger.info("Shutting down Movie Recommendation Engine.")


app = FastAPI(
    title="Movie Recommendation Engine",
    description=(
        "A hybrid content-based + collaborative filtering movie recommendation system "
        "powered by MovieLens data, FastAPI, and scikit-learn."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

# ─────────────────────────── CORS ───────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ─────────────────────────── Routers ───────────────────────────
app.include_router(movies.router)
app.include_router(users.router)


# ─────────────────────────── Health ───────────────────────────
@app.get("/health", response_model=HealthResponse, tags=["system"])
def health_check(db=None) -> HealthResponse:
    """
    Health check endpoint.

    Returns basic system status including movie and rating counts.
    """
    from app.database import SessionLocal as SL

    session = SL()
    try:
        movie_count = session.query(Movie).count()
        rating_count = session.query(Rating).count()
    finally:
        session.close()

    return HealthResponse(
        status="ok",
        movie_count=movie_count,
        rating_count=rating_count,
    )


@app.get("/", tags=["system"])
def root() -> dict:
    """Root redirect info."""
    return {
        "message": "Movie Recommendation Engine API",
        "docs": "/docs",
        "health": "/health",
    }
