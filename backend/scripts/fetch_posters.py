#!/usr/bin/env python3
"""
Batch poster pre-fetch script.

Pre-fetches TMDb poster URLs for all movies in the database and caches
them in the movies.poster_url column. After running this script, all
movie pages will load instantly with real poster images.

Usage:
    cd backend
    source venv/bin/activate
    python scripts/fetch_posters.py [--limit N] [--force]

Options:
    --limit N    Only fetch posters for N movies (useful for testing)
    --force      Re-fetch posters for movies where poster_url is NULL
                 even if poster_fetched=1 (overrides the sentinel)

Requirements:
    - TMDB_API_KEY must be set in .env or as an environment variable
    - See .env.example for instructions on getting a free TMDb API key
"""

import sys
import time
import logging
import argparse
from pathlib import Path

# Allow running from the backend/ directory
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import settings
from app.database import create_tables, run_migrations, SessionLocal
from app.models import Movie
from app.services.tmdb import _fetch_poster_from_tmdb

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
)
logger = logging.getLogger("fetch_posters")


def run(limit: int = None, force: bool = False) -> None:
    """
    Execute the batch poster pre-fetch.

    Args:
        limit: Max number of movies to process (None = all).
        force: If True, re-fetch for movies with poster_fetched=1 but poster_url=None.
    """
    api_key = settings.tmdb_api_key.strip()
    if not api_key:
        logger.error(
            "TMDB_API_KEY is not set.\n"
            "Get a free key at https://www.themoviedb.org/settings/api and add it to backend/.env"
        )
        sys.exit(1)

    create_tables()
    run_migrations()
    db = SessionLocal()

    try:
        query = db.query(Movie)
        if not force:
            # Only unfetched movies
            query = query.filter(Movie.poster_fetched == 0)
        else:
            # Force re-fetch: only movies that are fetched but have no poster
            query = query.filter(Movie.poster_url == None)  # noqa: E711

        if limit:
            query = query.limit(limit)

        movies = query.all()
        total = len(movies)
        logger.info("Fetching posters for %d movies...", total)

        fetched = 0
        found = 0
        failed = 0

        for i, movie in enumerate(movies, start=1):
            try:
                poster_url, backdrop_url = _fetch_poster_from_tmdb(movie.title, api_key)
                movie.poster_url = poster_url
                movie.backdrop_url = backdrop_url
                movie.poster_fetched = 1
                db.commit()

                if poster_url or backdrop_url:
                    found += 1
                    logger.info("[%d/%d] ✓ %s", i, total, movie.title)
                else:
                    logger.info("[%d/%d] ✗ No images — %s", i, total, movie.title)

                fetched += 1

            except Exception as exc:
                failed += 1
                db.rollback()
                logger.warning("[%d/%d] ERROR for %s: %s", i, total, movie.title, exc)

            # Respect TMDb rate limit: 40 req/10s = 1 req/250ms
            time.sleep(0.26)

        logger.info(
            "Done! %d processed, %d with poster, %d without, %d errors",
            fetched, found, fetched - found, failed,
        )

    finally:
        db.close()


def main() -> None:
    """Parse CLI arguments and run the fetch."""
    parser = argparse.ArgumentParser(description="Pre-fetch TMDb poster URLs for all movies")
    parser.add_argument("--limit", type=int, default=None, help="Max movies to process")
    parser.add_argument("--force", action="store_true", help="Re-fetch movies with no poster")
    args = parser.parse_args()
    run(limit=args.limit, force=args.force)


if __name__ == "__main__":
    main()
