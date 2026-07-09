"""
Collaborative filtering recommendation service.

Uses a user-based K-Nearest Neighbors approach:
1. Build a user-item rating matrix from the database.
2. For a given user, find K most similar users (cosine distance on ratings vectors).
3. Aggregate the similar users' ratings as a weighted average (excluding already-rated movies).
4. Cold-start fallback: when a user has no ratings, return top-N movies by average_rating
   (with a minimum ratings count threshold to avoid obscure films).

The KNN model is built once at startup and cached in memory.
"""

import logging
from dataclasses import dataclass, field
from typing import Optional

import numpy as np
import pandas as pd
from sklearn.neighbors import NearestNeighbors
from sqlalchemy.orm import Session

from app.config import settings
from app.models import Movie, Rating

logger = logging.getLogger(__name__)


@dataclass
class CollabModel:
    """
    In-memory collaborative filtering model.

    Attributes:
        user_item_df: DataFrame where rows=users, columns=movies, values=ratings (0 if unrated).
        knn: Fitted NearestNeighbors model (operates on user vectors).
        user_ids: Ordered list of user IDs (DataFrame index order).
        movie_ids: Ordered list of movie IDs (DataFrame column order).
        user_to_index: Mapping from user_id → DataFrame row index.
    """

    user_item_df: Optional[pd.DataFrame] = None
    knn: Optional[NearestNeighbors] = None
    user_ids: list[int] = field(default_factory=list)
    movie_ids: list[int] = field(default_factory=list)
    user_to_index: dict[int, int] = field(default_factory=dict)


# Module-level singleton
_model: CollabModel = CollabModel()


def build_collab_model(db: Session) -> CollabModel:
    """
    Build and cache the collaborative filtering KNN model.

    Constructs a user-item matrix, fills missing values with 0,
    and fits a NearestNeighbors model using cosine distance.

    Args:
        db: Active SQLAlchemy session.

    Returns:
        The populated CollabModel (also stored in the module singleton).
    """
    global _model

    logger.info("Building collaborative filtering model...")

    ratings = db.query(Rating.user_id, Rating.movie_id, Rating.rating).all()
    if not ratings:
        logger.warning("No ratings in DB — collaborative model will be empty")
        _model = CollabModel()
        return _model

    df = pd.DataFrame(ratings, columns=["user_id", "movie_id", "rating"])
    user_item = df.pivot_table(
        index="user_id", columns="movie_id", values="rating", fill_value=0.0
    )

    user_ids = list(user_item.index)
    movie_ids = list(user_item.columns)
    user_to_index = {uid: i for i, uid in enumerate(user_ids)}

    matrix = user_item.values.astype(np.float32)

    n_neighbors = min(settings.collab_n_neighbors + 1, len(user_ids))
    knn = NearestNeighbors(
        n_neighbors=n_neighbors,
        metric="cosine",
        algorithm="brute",    # brute-force is fastest for sparse, high-dim data
        n_jobs=-1,
    )
    knn.fit(matrix)

    _model = CollabModel(
        user_item_df=user_item,
        knn=knn,
        user_ids=user_ids,
        movie_ids=movie_ids,
        user_to_index=user_to_index,
    )

    logger.info(
        "Collaborative model built: %d users × %d movies",
        len(user_ids),
        len(movie_ids),
    )
    return _model


def get_user_recommendations(
    user_id: int,
    top_n: int = None,
    db: Optional[Session] = None,
) -> tuple[list[tuple[int, float]], str]:
    """
    Return top-N movie recommendations for a user via user-based KNN.

    If the user has no ratings or is not in the model, falls back to
    cold_start_recommendations().

    Args:
        user_id: Target user ID.
        top_n: Number of results to return. Defaults to settings.collab_top_n.
        db: Session required only for the cold-start fallback.

    Returns:
        Tuple of ([(movie_id, score), ...], strategy_label).
        strategy_label is one of: 'collaborative', 'cold_start'.
    """
    if top_n is None:
        top_n = settings.collab_top_n

    # Cold-start: model not built or user not in model
    if _model.user_item_df is None or user_id not in _model.user_to_index:
        logger.info("User %d not in model — using cold-start fallback", user_id)
        if db is None:
            return [], "cold_start"
        return cold_start_recommendations(db, top_n), "cold_start"

    user_idx = _model.user_to_index[user_id]
    user_vector = _model.user_item_df.values[user_idx].reshape(1, -1)

    # NearestNeighbors returns (distances, indices) — distance is cosine distance
    distances, indices = _model.knn.kneighbors(user_vector)

    # Skip the first result (the user itself)
    neighbor_distances = distances.flatten()[1:]
    neighbor_indices = indices.flatten()[1:]

    if len(neighbor_indices) == 0:
        if db is None:
            return [], "cold_start"
        return cold_start_recommendations(db, top_n), "cold_start"

    # Convert cosine distance → cosine similarity
    neighbor_similarities = 1.0 - neighbor_distances

    # Movies already rated by this user — exclude from recommendations
    already_rated: set[int] = set(
        int(mid)
        for mid, r in zip(_model.movie_ids, _model.user_item_df.values[user_idx])
        if r > 0
    )

    # Weighted aggregate score per movie across neighbors
    scores: dict[int, float] = {}
    weight_sums: dict[int, float] = {}

    for neighbor_idx, sim in zip(neighbor_indices, neighbor_similarities):
        if sim <= 0:
            continue
        neighbor_ratings = _model.user_item_df.values[neighbor_idx]
        for col_idx, movie_id in enumerate(_model.movie_ids):
            movie_id = int(movie_id)
            rating = float(neighbor_ratings[col_idx])
            if rating > 0 and movie_id not in already_rated:
                scores[movie_id] = scores.get(movie_id, 0.0) + sim * rating
                weight_sums[movie_id] = weight_sums.get(movie_id, 0.0) + sim

    if not scores:
        if db is None:
            return [], "cold_start"
        return cold_start_recommendations(db, top_n), "cold_start"

    n_neighbors_total = len(neighbor_indices)

    # Score = (weighted_avg_rating / 5.0) * coverage_factor
    #
    # coverage_factor = weight_sum / max_possible_weight
    # where max_possible_weight = sum of all neighbor similarities
    # This means a movie recommended by more high-similarity neighbors scores higher,
    # even if all raw ratings are 5.0 — creating meaningful differentiation.
    #
    # Example:
    #   Movie A: 3 neighbors (sim=0.9,0.8,0.7) all gave 5.0 → high coverage → ~95%
    #   Movie B: 1 neighbor  (sim=0.3)          gave 5.0  → low coverage  → ~25%
    max_weight = sum(float(s) for s in neighbor_similarities if s > 0)
    if max_weight == 0:
        max_weight = 1.0

    normalized: list[tuple[int, float]] = []
    for mid in scores:
        weighted_avg = scores[mid] / weight_sums[mid]          # predicted rating (0-5)
        coverage = weight_sums[mid] / max_weight                # fraction of neighbor confidence
        final_score = (weighted_avg / 5.0) * coverage           # combined meaningful score (0-1)
        normalized.append((mid, round(final_score, 6)))

    normalized.sort(key=lambda x: x[1], reverse=True)

    return normalized[:top_n], "collaborative"


def cold_start_recommendations(
    db: Session,
    top_n: int = None,
) -> list[tuple[int, float]]:
    """
    Popularity-based fallback for users with no ratings (cold start).

    Returns movies with the highest average_rating that also have at least
    `settings.cold_start_min_ratings` ratings, to avoid obscure movies.

    Args:
        db: Active SQLAlchemy session.
        top_n: Number of results. Defaults to settings.collab_top_n.

    Returns:
        List of (movie_id, normalized_score) tuples.
    """
    if top_n is None:
        top_n = settings.collab_top_n

    movies = (
        db.query(Movie)
        .filter(Movie.rating_count >= settings.cold_start_min_ratings)
        .order_by(Movie.average_rating.desc(), Movie.rating_count.desc())
        .limit(top_n)
        .all()
    )

    if not movies:
        # Last resort: return any movies
        movies = (
            db.query(Movie)
            .order_by(Movie.average_rating.desc())
            .limit(top_n)
            .all()
        )

    # Normalize scores to [0, 1] range relative to max rating (5.0)
    return [(m.id, round(m.average_rating / 5.0, 4)) for m in movies]


def get_model() -> CollabModel:
    """
    Return the current module-level collaborative model.

    Returns:
        The CollabModel singleton.
    """
    return _model
