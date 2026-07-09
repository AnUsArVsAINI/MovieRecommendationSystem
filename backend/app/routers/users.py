"""
User-related API endpoints.

Routes:
    GET  /users/{user_id}/recommendations — hybrid recommendations for a user
    POST /users/{user_id}/ratings         — submit or update a movie rating
"""

import logging

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Movie, Rating
from app.schemas import (
    RatingCreate,
    RatingResponse,
    RecommendationItem,
    RecommendationsResponse,
)
from app.services import collaborative, hybrid as hybrid_service
from app.services.tmdb import batch_enrich_with_posters
from app.config import settings

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/users", tags=["users"])


@router.get(
    "/{user_id}/recommendations",
    response_model=RecommendationsResponse,
    summary="Get hybrid movie recommendations for a user",
)
def get_recommendations(
    user_id: int,
    limit: int = Query(default=10, ge=1, le=50, description="Number of recommendations"),
    alpha: float = Query(
        default=None,
        ge=0.0,
        le=1.0,
        description="Content weight (0=pure collaborative, 1=pure content). Defaults to server setting.",
    ),
    movie_id: int = Query(
        default=None,
        description="Optional seed movie ID for the content-based component",
    ),
    db: Session = Depends(get_db),
) -> RecommendationsResponse:
    """
    Return hybrid movie recommendations for the given user.

    Blends content-based and collaborative filtering. Falls back to
    popularity-based cold-start if the user has no ratings.

    Args:
        user_id: Target user ID.
        limit: Number of recommendations to return.
        alpha: Optional override for the content/collaborative blend weight.
        movie_id: Optional seed movie for the content component.
        db: Injected database session.

    Returns:
        RecommendationsResponse with recommendations and strategy label.
    """
    effective_alpha = alpha if alpha is not None else settings.hybrid_alpha

    recs_raw, strategy = hybrid_service.get_hybrid_recommendations(
        user_id=user_id,
        movie_id=movie_id,
        top_n=limit,
        alpha=effective_alpha,
        db=db,
    )

    if not recs_raw:
        return RecommendationsResponse(
            user_id=user_id, strategy=strategy, recommendations=[]
        )

    rec_ids = [mid for mid, _ in recs_raw]
    score_map = {mid: score for mid, score in recs_raw}

    movies = db.query(Movie).filter(Movie.id.in_(rec_ids)).all()
    movie_map = {m.id: m for m in movies}

    # Enrich with poster URLs (cached after first fetch)
    poster_map = batch_enrich_with_posters(list(movie_map.values()), db)

    recommendations: list[RecommendationItem] = []
    for mid in rec_ids:
        movie = movie_map.get(mid)
        if movie is None:
            continue
            
        t_data = poster_map.get(mid, {})
        
        recommendations.append(
            RecommendationItem(
                id=movie.id,
                title=movie.title,
                genres=movie.genres,
                average_rating=movie.average_rating,
                rating_count=movie.rating_count,
                score=round(score_map[mid], 4),
                poster_url=t_data.get("poster_url"),
                backdrop_url=t_data.get("backdrop_url"),
            )
        )

    return RecommendationsResponse(
        user_id=user_id,
        strategy=strategy,
        recommendations=recommendations,
    )


@router.post(
    "/{user_id}/ratings",
    response_model=RatingResponse,
    status_code=200,
    summary="Submit or update a movie rating",
)
def submit_rating(
    user_id: int,
    payload: RatingCreate,
    db: Session = Depends(get_db),
) -> RatingResponse:
    """
    Create or update a rating for a movie.

    Handles duplicates gracefully: if the user already rated this movie,
    the rating is updated rather than rejected.

    Args:
        user_id: The user submitting the rating.
        payload: RatingCreate with movie_id and rating (0.5-5.0 in 0.5 steps).
        db: Injected database session.

    Returns:
        RatingResponse confirming the rating and whether it was an update.

    Raises:
        404: If the movie does not exist.
        422: If rating is out of valid range (handled by Pydantic).
    """
    # Validate movie exists
    movie = db.get(Movie, payload.movie_id)
    if movie is None:
        raise HTTPException(
            status_code=404, detail=f"Movie {payload.movie_id} not found"
        )

    # Check for existing rating (upsert)
    existing = (
        db.query(Rating)
        .filter(Rating.user_id == user_id, Rating.movie_id == payload.movie_id)
        .first()
    )

    updated = False
    try:
        if existing:
            existing.rating = payload.rating
            updated = True
        else:
            new_rating = Rating(
                user_id=user_id,
                movie_id=payload.movie_id,
                rating=payload.rating,
            )
            db.add(new_rating)

        db.commit()

        # Update movie stats incrementally
        _update_movie_stats(db, movie)

    except IntegrityError as exc:
        db.rollback()
        logger.error("IntegrityError saving rating for user=%d movie=%d: %s", user_id, payload.movie_id, exc)
        raise HTTPException(status_code=409, detail="Rating conflict — please retry") from exc
    except Exception as exc:
        db.rollback()
        logger.error("Unexpected error saving rating: %s", exc)
        raise HTTPException(status_code=500, detail="Failed to save rating") from exc

    return RatingResponse(
        user_id=user_id,
        movie_id=payload.movie_id,
        rating=payload.rating,
        updated=updated,
    )


def _update_movie_stats(db: Session, movie: Movie) -> None:
    """
    Recompute and persist average_rating and rating_count for a single movie.

    Args:
        db: Active database session.
        movie: The Movie ORM object to update.
    """
    from sqlalchemy import func as sqlfunc

    result = (
        db.query(
            sqlfunc.count(Rating.id).label("cnt"),
            sqlfunc.avg(Rating.rating).label("avg"),
        )
        .filter(Rating.movie_id == movie.id)
        .one()
    )

    if result.cnt:
        movie.rating_count = result.cnt
        movie.average_rating = round(float(result.avg), 4)
        db.commit()
