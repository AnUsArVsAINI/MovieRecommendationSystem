"""
Fuzzy title search service.

Uses rapidfuzz to perform typo-tolerant, partial-match search over
all movie titles. Titles are indexed in memory at startup.
"""

import logging
from typing import Optional

from rapidfuzz import process, fuzz, utils as fuzz_utils
from sqlalchemy.orm import Session

from app.config import settings
from app.models import Movie

logger = logging.getLogger(__name__)


# Module-level search index: list of (movie_id, title) pairs
_search_index: list[tuple[int, str]] = []


def build_search_index(db: Session) -> int:
    """
    Build the in-memory search index from all movie titles in the database.

    Args:
        db: Active SQLAlchemy session.

    Returns:
        Number of movies indexed.
    """
    global _search_index

    movies = db.query(Movie.id, Movie.title).all()
    _search_index = [(m.id, m.title) for m in movies]
    logger.info("Search index built: %d titles", len(_search_index))
    return len(_search_index)


def search_movies(
    query: str,
    top_n: int = None,
    score_cutoff: int = None,
) -> list[tuple[int, str, float]]:
    """
    Fuzzy-search movie titles and return the best matches.

    Uses `WRatio` scorer from rapidfuzz which combines multiple strategies
    (token set ratio, partial ratio, etc.) for robust matching.

    Args:
        query: User search string. Must be non-empty.
        top_n: Maximum number of results. Defaults to settings.search_top_n.
        score_cutoff: Minimum score threshold (0-100). Defaults to settings.fuzzy_score_cutoff.

    Returns:
        List of (movie_id, title, score) tuples sorted by descending score.

    Raises:
        ValueError: If query is empty.
    """
    query = query.strip()
    if not query:
        raise ValueError("Search query must not be empty")

    if top_n is None:
        top_n = settings.search_top_n
    if score_cutoff is None:
        score_cutoff = settings.fuzzy_score_cutoff

    if not _search_index:
        logger.warning("Search index is empty — was build_search_index() called?")
        return []

    # Extract movie titles for rapidfuzz
    choices = [title for _, title in _search_index]

    matches = process.extract(
        query,
        choices,
        scorer=fuzz.WRatio,
        processor=fuzz_utils.default_process,   # lowercases + strips punctuation
        limit=top_n,
        score_cutoff=score_cutoff,
    )

    results: list[tuple[int, str, float]] = []
    for title, score, idx in matches:
        movie_id = _search_index[idx][0]
        results.append((movie_id, title, float(score)))

    return results


def get_index_size() -> int:
    """
    Return the number of titles currently in the search index.

    Returns:
        Index size.
    """
    return len(_search_index)
