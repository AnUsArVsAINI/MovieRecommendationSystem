"""
TMDb (The Movie Database) poster fetching service.

Fetches and caches movie poster URLs using the free TMDb API.

Getting a free API key:
    1. Go to https://www.themoviedb.org/signup and create a free account.
    2. Go to https://www.themoviedb.org/settings/api and request an API key (v3 auth).
    3. Copy the "API Key (v3 auth)" value.
    4. Set it in backend/.env:   TMDB_API_KEY=your_key_here
    5. Restart the backend server.

Caching strategy:
    - poster_url     — stores the full URL if found (e.g. https://image.tmdb.org/t/p/w500/abc.jpg)
    - poster_fetched — 1 once we've attempted a lookup, so we never call TMDb twice for the same movie
    - If TMDb returns no results or the API key is absent/invalid, poster_url stays None
      and the frontend falls back to the gradient placeholder.

Rate limits:
    - TMDb free tier: 40 requests per 10 seconds — well within normal usage.
    - All results cached in DB after first fetch.
"""

import logging
import re
import time
from typing import Optional

import httpx
from sqlalchemy.orm import Session

from app.config import settings
from app.models import Movie

logger = logging.getLogger(__name__)

TMDB_API_BASE = "https://api.themoviedb.org/3"
TMDB_IMAGE_BASE = "https://image.tmdb.org/t/p/w500"
TMDB_REQUEST_TIMEOUT = 5.0    # seconds per request


def _parse_title_year(raw_title: str) -> tuple[str, Optional[int]]:
    """
    Extract a clean title and release year from MovieLens format.

    MovieLens titles follow the pattern: "Movie Title (Year)"
    Some titles include subtitles like "Movie, The (1995)".

    Args:
        raw_title: Raw MovieLens title string.

    Returns:
        Tuple of (clean_title, year_int_or_None).
    """
    raw_title = raw_title.strip()
    match = re.match(r"^(.*?)\s*\((\d{4})\)\s*$", raw_title)
    if match:
        title = match.group(1).strip()
        year = int(match.group(2))
        return title, year
    return raw_title, None


def _fetch_poster_from_tmdb(title: str, api_key: str) -> tuple[Optional[str], Optional[str]]:
    """
    Query TMDb search API to find a movie poster URL and backdrop URL.

    Tries with year first for precision, then falls back to year-less search
    if no results are found.

    Args:
        title: Clean movie title (without year suffix).
        api_key: TMDb v3 API key.

    Returns:
        Tuple of (poster_url, backdrop_url). None for either if not found.
    """
    clean_title, year = _parse_title_year(title)

    def _search(params: dict) -> tuple[Optional[str], Optional[str]]:
        """Execute one TMDb search and return (poster_url, backdrop_url) if found."""
        try:
            with httpx.Client(timeout=TMDB_REQUEST_TIMEOUT) as client:
                resp = client.get(f"{TMDB_API_BASE}/search/movie", params=params)
                resp.raise_for_status()
                results = resp.json().get("results", [])
                for result in results:
                    p_path = result.get("poster_path")
                    b_path = result.get("backdrop_path")
                    if p_path or b_path:
                        return (
                            f"{TMDB_IMAGE_BASE}{p_path}" if p_path else None,
                            f"{TMDB_IMAGE_BASE}{b_path}" if b_path else None,
                        )
        except httpx.HTTPStatusError as exc:
            logger.warning("TMDb HTTP error for %r: %s", title, exc.response.status_code)
        except httpx.RequestError as exc:
            logger.warning("TMDb request error for %r: %s", title, exc)
        return None, None

    base_params = {
        "api_key": api_key,
        "query": clean_title,
        "include_adult": False,
        "language": "en-US",
    }

    # Try with year first (more precise)
    if year:
        result = _search({**base_params, "year": year})
        if result:
            return result

    # Fallback: search without year constraint
    return _search(base_params)


def get_or_fetch_poster(movie: Movie, db: Session) -> dict[str, Optional[str]]:
    """
    Return a movie's poster and backdrop URLs, fetching from TMDb if not yet cached.

    Uses a two-flag caching system:
        - If poster_fetched == 1: return cached poster_url and backdrop_url
        - If poster_fetched == 0: attempt TMDb fetch, set poster_fetched = 1, cache result

    This ensures we never make more than one TMDb API call per movie.

    Args:
        movie: Movie ORM object (will be mutated and committed on first fetch).
        db: Active SQLAlchemy session.

    Returns:
        Dict with 'poster_url' and 'backdrop_url'.
    """
    # Already attempted — return cached value (even if None)
    if movie.poster_fetched:
        return {"poster_url": movie.poster_url, "backdrop_url": movie.backdrop_url}

    # No API key configured → skip fetch, mark as attempted
    api_key = settings.tmdb_api_key.strip()
    if not api_key:
        movie.poster_fetched = 1
        try:
            db.commit()
        except Exception:
            db.rollback()
        return {"poster_url": None, "backdrop_url": None}

    # Fetch from TMDb
    poster_url, backdrop_url = _fetch_poster_from_tmdb(movie.title, api_key)

    # Persist result
    try:
        movie.poster_url = poster_url
        movie.backdrop_url = backdrop_url
        movie.poster_fetched = 1
        db.commit()
        if poster_url or backdrop_url:
            logger.debug("Cached images for %r", movie.title)
        else:
            logger.debug("No images found on TMDb for %r", movie.title)
    except Exception as exc:
        db.rollback()
        logger.warning("Failed to cache images for movie %d: %s", movie.id, exc)

    return {"poster_url": poster_url, "backdrop_url": backdrop_url}


def batch_enrich_with_posters(
    movies: list[Movie],
    db: Session,
    delay_between_requests: float = 0.1,
) -> dict[int, dict[str, Optional[str]]]:
    """
    Fetch and cache poster and backdrop URLs for a list of movies.

    Movies with poster_fetched=1 are returned instantly from cache.
    Unfetched movies are queried from TMDb with a small delay between
    requests to stay well within rate limits.

    Args:
        movies: List of Movie ORM objects.
        db: Active SQLAlchemy session.
        delay_between_requests: Seconds to wait between API calls (default 0.1).

    Returns:
        Dict mapping movie_id → dict with poster_url and backdrop_url.
    """
    result: dict[int, dict[str, Optional[str]]] = {}

    for movie in movies:
        if movie.poster_fetched:
            result[movie.id] = {"poster_url": movie.poster_url, "backdrop_url": movie.backdrop_url}
        else:
            result[movie.id] = get_or_fetch_poster(movie, db)
            # Small delay for unfetched movies to respect rate limits
            if not movie.poster_fetched:
                time.sleep(delay_between_requests)

    return result
