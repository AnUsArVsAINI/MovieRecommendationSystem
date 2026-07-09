"""
Movie-related API endpoints.

Routes:
    GET  /movies/search            — fuzzy title search
    GET  /movies/{movie_id}/similar — content-based similar movies
"""

import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Movie
from app.schemas import (
    MovieBase,
    MovieSearchResult,
    SearchResponse,
    SimilarMoviesResponse,
)
from app.services import content_based, search as search_service
from app.services.tmdb import batch_enrich_with_posters
from app.config import settings

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/movies", tags=["movies"])


def _movie_to_base(movie: Movie, tmdb_data: Optional[dict] = None) -> MovieBase:
    """
    Convert a Movie ORM object to a MovieBase schema.

    Args:
        movie: SQLAlchemy Movie instance.
        tmdb_data: Optional dict with 'poster_url' and 'backdrop_url'.

    Returns:
        MovieBase Pydantic model.
    """
    poster_url = tmdb_data.get("poster_url") if tmdb_data else movie.poster_url
    backdrop_url = tmdb_data.get("backdrop_url") if tmdb_data else movie.backdrop_url

    return MovieBase(
        id=movie.id,
        title=movie.title,
        genres=movie.genres,
        rating_count=movie.rating_count,
        average_rating=movie.average_rating,
        poster_url=poster_url,
        backdrop_url=backdrop_url,
    )


@router.get("/search", response_model=SearchResponse, summary="Fuzzy search movies by title")
def search_movies(
    q: str = Query(..., min_length=1, max_length=200, description="Search query"),
    limit: int = Query(default=20, ge=1, le=100, description="Max results to return"),
    db: Session = Depends(get_db),
) -> SearchResponse:
    """
    Search for movies by title using fuzzy matching.

    Handles typos and partial matches gracefully. Returns an empty list
    (not an error) when no results match the score threshold.
    Poster URLs are fetched/returned from cache for each result.

    Args:
        q: Title search query (1-200 characters).
        limit: Maximum number of results.
        db: Injected database session.

    Returns:
        SearchResponse with matching movies sorted by relevance score.
    """
    try:
        matches = search_service.search_movies(query=q, top_n=limit)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    if not matches:
        return SearchResponse(query=q, results=[])

    # Fetch full movie details for matched IDs
    movie_ids = [mid for mid, _, _ in matches]
    score_map = {mid: score for mid, _, score in matches}

    movies = db.query(Movie).filter(Movie.id.in_(movie_ids)).all()
    movie_map = {m.id: m for m in movies}

    # Enrich with poster URLs (cached; only calls TMDb API for uncached movies)
    poster_map = batch_enrich_with_posters(list(movie_map.values()), db)

    results: list[MovieSearchResult] = []
    for mid in movie_ids:
        movie = movie_map.get(mid)
        if movie is None:
            continue
            
        t_data = poster_map.get(mid, {})
        
        results.append(
            MovieSearchResult(
                id=movie.id,
                title=movie.title,
                genres=movie.genres,
                average_rating=movie.average_rating,
                rating_count=movie.rating_count,
                score=round(score_map[mid], 2),
                poster_url=t_data.get("poster_url"),
                backdrop_url=t_data.get("backdrop_url"),
            )
        )

    return SearchResponse(query=q, results=results)


@router.get(
    "/{movie_id}/similar",
    response_model=SimilarMoviesResponse,
    summary="Get content-based similar movies",
)
def get_similar_movies(
    movie_id: int,
    limit: int = Query(default=10, ge=1, le=50, description="Number of similar movies"),
    db: Session = Depends(get_db),
) -> SimilarMoviesResponse:
    """
    Return movies similar to the given movie_id using TF-IDF cosine similarity.
    Also fetches and caches poster URLs for all returned movies.

    Args:
        movie_id: Source movie ID (must exist in the database).
        limit: Number of similar movies to return (1-50).
        db: Injected database session.

    Returns:
        SimilarMoviesResponse with source movie and list of similar movies.

    Raises:
        404: If the source movie is not found.
        503: If the content model is not initialized.
    """
    source_movie = db.get(Movie, movie_id)
    if source_movie is None:
        raise HTTPException(status_code=404, detail=f"Movie {movie_id} not found")

    try:
        similar = content_based.get_similar_movies(movie_id=movie_id, top_n=limit)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except ValueError:
        # Movie exists in DB but not in TF-IDF model (edge case: ingested after model build)
        logger.warning("Movie %d not in content model — returning empty similar list", movie_id)
        similar = []

    # Always enrich source movie with poster
    source_poster_map = batch_enrich_with_posters([source_movie], db)

    if not similar:
        return SimilarMoviesResponse(
            source_movie=_movie_to_base(source_movie, source_poster_map.get(source_movie.id)),
            recommendations=[],
        )

    similar_ids = [mid for mid, _ in similar]
    movies = db.query(Movie).filter(Movie.id.in_(similar_ids)).all()
    movie_map = {m.id: m for m in movies}

    # Enrich all similar movies with posters
    poster_map = batch_enrich_with_posters(list(movie_map.values()), db)

    recommendations = [
        _movie_to_base(movie_map[mid], poster_map.get(mid))
        for mid in similar_ids
        if mid in movie_map
    ]

    return SimilarMoviesResponse(
        source_movie=_movie_to_base(source_movie, source_poster_map.get(source_movie.id)),
        recommendations=recommendations,
    )
