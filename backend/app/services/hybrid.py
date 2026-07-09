"""
Hybrid recommendation service.

Blends content-based and collaborative filtering scores using a
configurable alpha weight:

    hybrid_score = alpha * content_score + (1 - alpha) * collab_score

Score normalization strategy:
  - Collaborative scores are raw weighted-average predicted ratings (0–5 scale).
    They are divided by 5.0 so that a predicted 4.5-star rating = 0.90 (90% match).
    This is absolute normalization — the % is semantically meaningful.
  - Content-based scores are cosine similarities already in [0, 1].
    Min-max is applied to spread the range (useful when all similarities are
    clustered in, e.g., 0.1–0.3).
  - Cold-start scores are average_rating / 5.0, already [0, 1].

The old min-max normalization for collaborative scores was broken: when all
predicted ratings are equal (e.g. all 5.0 because each neighbor gave exactly
one 5-star rating), min-max collapses to 0 denominator → every score 1.0 →
blended with content-zeros yields 0.5 or 0.0 regardless of rating quality.
"""

import logging
from typing import Optional

from sqlalchemy.orm import Session

from app.config import settings
from app.services import content_based, collaborative

logger = logging.getLogger(__name__)


def _normalize_collab(scores: list[tuple[int, float]]) -> dict[int, float]:
    """
    Pass-through normalization for collaborative scores.

    The collaborative service now returns scores already in [0, 1]:
        score = (weighted_avg_rating / 5.0) * coverage_factor

    This function simply clamps to [0, 1] as a safety guard.

    Args:
        scores: List of (movie_id, score_0_to_1) tuples from collaborative service.

    Returns:
        Dict mapping movie_id → score clamped to [0, 1].
    """
    if not scores:
        return {}
    return {mid: min(max(score, 0.0), 1.0) for mid, score in scores}


def _normalize_content(scores: list[tuple[int, float]]) -> dict[int, float]:
    """
    Normalize content-based cosine similarity scores using min-max.

    Cosine similarity is already in [0, 1] but the interesting signal is often
    compressed into a narrow range (e.g. 0.15–0.40). Min-max spreads this range
    to fill [0, 1] for better blending contrast.

    Falls back to returning all 1.0 when all scores are identical.

    Args:
        scores: List of (movie_id, cosine_similarity) tuples.

    Returns:
        Dict mapping movie_id → normalized score in [0, 1].
    """
    if not scores:
        return {}

    values = [s for _, s in scores]
    min_val = min(values)
    max_val = max(values)
    denom = max_val - min_val

    if denom == 0:
        return {mid: max_val for mid, _ in scores}  # preserve original value, not forced 1.0

    return {mid: (score - min_val) / denom for mid, score in scores}


def get_hybrid_recommendations(
    user_id: int,
    movie_id: Optional[int] = None,
    top_n: int = None,
    alpha: float = None,
    db: Optional[Session] = None,
) -> tuple[list[tuple[int, float]], str]:
    """
    Produce hybrid recommendations by blending content + collaborative scores.

    When movie_id is provided, uses content similarity as the content signal.
    When movie_id is None, the content signal is skipped and pure collaborative
    (or cold-start) scores are returned.

    Score semantics of the returned values:
        1.0 = 100% match (predicted ~5-star rating or perfect content similarity)
        0.0 = 0%  match  (predicted 0-star rating or zero content similarity)

    Args:
        user_id: Target user for collaborative filtering.
        movie_id: Optional seed movie for content-based component.
        top_n: Number of recommendations to return.
        alpha: Content weight in [0, 1]. Defaults to settings.hybrid_alpha.
               0 = pure collaborative, 1 = pure content-based.
        db: Active session (required for cold-start fallback).

    Returns:
        Tuple of ([(movie_id, hybrid_score), ...], strategy_label).
    """
    if top_n is None:
        top_n = settings.collab_top_n
    if alpha is None:
        alpha = settings.hybrid_alpha

    # ── Collaborative component ──────────────────────────────────────────
    collab_raw, collab_strategy = collaborative.get_user_recommendations(
        user_id=user_id, top_n=top_n * 3, db=db
    )

    # FIXED: use /5.0 normalization, not min-max
    collab_norm = _normalize_collab(collab_raw)

    logger.debug(
        "Hybrid: user=%d strategy=%s collab_scores=%s",
        user_id,
        collab_strategy,
        [(mid, f"{s:.3f}") for mid, s in list(collab_norm.items())[:5]],
    )

    # ── Content component ─────────────────────────────────────────────────
    content_norm: dict[int, float] = {}
    if movie_id is not None:
        try:
            content_raw = content_based.get_similar_movies(movie_id=movie_id, top_n=top_n * 3)
            content_norm = _normalize_content(content_raw)
        except (ValueError, RuntimeError) as exc:
            logger.warning("Content model lookup failed for movie %d: %s", movie_id, exc)

    # ── Blend ─────────────────────────────────────────────────────────────
    all_movie_ids = set(collab_norm) | set(content_norm)

    if not all_movie_ids:
        return [], collab_strategy

    blended: list[tuple[int, float]] = []

    if not content_norm:
        # Pure collaborative (or cold-start) — no content signal available.
        # Return collaborative scores directly without any alpha-blending,
        # so a 100% collab match score isn't halved by the missing content term.
        for mid, score in collab_norm.items():
            blended.append((mid, round(score, 6)))
    elif not collab_norm:
        # Pure content signal only
        for mid, score in content_norm.items():
            blended.append((mid, round(score, 6)))
    else:
        # Both signals available — apply weighted blend
        for mid in all_movie_ids:
            c_score = content_norm.get(mid, 0.0)
            u_score = collab_norm.get(mid, 0.0)
            hybrid = alpha * c_score + (1.0 - alpha) * u_score
            blended.append((mid, round(hybrid, 6)))

    blended.sort(key=lambda x: x[1], reverse=True)

    strategy = "hybrid" if content_norm else collab_strategy
    return blended[:top_n], strategy
