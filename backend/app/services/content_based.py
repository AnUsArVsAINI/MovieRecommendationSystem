"""
Content-based recommendation service.

Uses TF-IDF vectorization over each movie's genres and tags,
then computes cosine similarity to find the most similar movies.

The TF-IDF matrix is built once at startup and cached in memory.
"""

import logging
from dataclasses import dataclass, field
from typing import Optional

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import linear_kernel
from sqlalchemy.orm import Session

from app.config import settings
from app.models import Movie

logger = logging.getLogger(__name__)


@dataclass
class ContentModel:
    """
    In-memory TF-IDF model for content-based recommendations.

    Attributes:
        movie_ids: Ordered list of movie IDs matching the TF-IDF matrix rows.
        tfidf_matrix: Sparse TF-IDF matrix (n_movies × n_features).
        id_to_index: Mapping from movie_id → matrix row index.
        vectorizer: Fitted TfidfVectorizer instance.
    """

    movie_ids: list[int] = field(default_factory=list)
    tfidf_matrix: Optional[object] = None          # scipy sparse matrix
    id_to_index: dict[int, int] = field(default_factory=dict)
    vectorizer: Optional[TfidfVectorizer] = None


# Module-level singleton — built once during app startup
_model: ContentModel = ContentModel()


def build_content_model(db: Session) -> ContentModel:
    """
    Build and cache the TF-IDF model from the movies in the database.

    Combines genres and tags_text into a single document per movie.
    Genres use '|' as separators in MovieLens; we replace them with spaces
    so each genre becomes a separate token.

    Args:
        db: Active SQLAlchemy session.

    Returns:
        The populated ContentModel (also stored in the module singleton).
    """
    global _model

    logger.info("Building content-based TF-IDF model...")
    movies = db.query(Movie).all()

    if not movies:
        logger.warning("No movies found in DB — content model will be empty")
        _model = ContentModel()
        return _model

    movie_ids: list[int] = []
    documents: list[str] = []

    for movie in movies:
        genres_text = (movie.genres or "").replace("|", " ")
        tags_text = movie.tags_text or ""
        combined = f"{genres_text} {tags_text}".strip()
        movie_ids.append(movie.id)
        documents.append(combined if combined else "unknown")

    vectorizer = TfidfVectorizer(
        analyzer="word",
        ngram_range=(1, 2),     # unigrams + bigrams for richer matching
        min_df=1,
        stop_words="english",
        sublinear_tf=True,      # apply log(1+tf) to reduce dominance of high-frequency terms
    )

    tfidf_matrix = vectorizer.fit_transform(documents)
    id_to_index = {mid: idx for idx, mid in enumerate(movie_ids)}

    _model = ContentModel(
        movie_ids=movie_ids,
        tfidf_matrix=tfidf_matrix,
        id_to_index=id_to_index,
        vectorizer=vectorizer,
    )

    logger.info(
        "Content model built: %d movies, %d features",
        len(movie_ids),
        tfidf_matrix.shape[1],
    )
    return _model


def get_similar_movies(
    movie_id: int,
    top_n: int = None,
    db: Optional[Session] = None,
) -> list[tuple[int, float]]:
    """
    Return the top-N most similar movies to the given movie_id.

    Computes cosine similarity between the query movie's TF-IDF vector
    and all other movies using linear_kernel (efficient for sparse matrices).

    Args:
        movie_id: Source movie ID.
        top_n: Number of results to return. Defaults to settings.content_top_n.
        db: Optional session (only used if model needs rebuilding).

    Returns:
        List of (movie_id, similarity_score) tuples, descending by score.

    Raises:
        ValueError: If movie_id is not found in the model.
    """
    if top_n is None:
        top_n = settings.content_top_n

    if _model.tfidf_matrix is None:
        raise RuntimeError("Content model not built. Call build_content_model() first.")

    if movie_id not in _model.id_to_index:
        raise ValueError(f"Movie ID {movie_id} not found in content model")

    idx = _model.id_to_index[movie_id]
    query_vec = _model.tfidf_matrix[idx]

    # linear_kernel is equivalent to cosine_similarity for L2-normalized vectors
    # and is faster than sklearn's cosine_similarity for sparse matrices
    sim_scores = linear_kernel(query_vec, _model.tfidf_matrix).flatten()

    # Get top_n+1 indices (excluding the query itself at position 0)
    top_indices = np.argsort(sim_scores)[::-1][1 : top_n + 1]

    results: list[tuple[int, float]] = []
    for i in top_indices:
        score = float(sim_scores[i])
        if score > 0:
            results.append((_model.movie_ids[i], score))

    return results


def get_model() -> ContentModel:
    """
    Return the current module-level content model.

    Returns:
        The ContentModel singleton.
    """
    return _model
