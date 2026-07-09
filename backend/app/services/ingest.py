"""
Data ingestion service: loads MovieLens CSV files into the SQLite database.

Designed to be idempotent — re-running will upsert data without duplicates.
Malformed rows are skipped with a warning rather than crashing the process.
"""

import csv
import logging
from pathlib import Path
from typing import Optional

from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session
from sqlalchemy import func as sqlfunc

from app.config import settings
from app.models import Movie, Rating, Tag

logger = logging.getLogger(__name__)


# ─────────────────────────── Internal helpers ───────────────────────────

def _safe_float(value: str, field: str, row_num: int) -> Optional[float]:
    """
    Parse a string to float, returning None on failure.

    Args:
        value: Raw string value from CSV.
        field: Field name (for logging).
        row_num: CSV row number (for logging).

    Returns:
        Parsed float, or None if parsing fails.
    """
    try:
        return float(value)
    except (ValueError, TypeError):
        logger.warning("Row %d: cannot parse %s=%r as float — skipping field", row_num, field, value)
        return None


def _safe_int(value: str, field: str, row_num: int) -> Optional[int]:
    """
    Parse a string to int, returning None on failure.

    Args:
        value: Raw string value from CSV.
        field: Field name (for logging).
        row_num: CSV row number (for logging).

    Returns:
        Parsed int, or None if parsing fails.
    """
    try:
        return int(float(value))   # handles "123.0" style strings
    except (ValueError, TypeError):
        logger.warning("Row %d: cannot parse %s=%r as int — skipping field", row_num, field, value)
        return None


# ─────────────────────────── Public ingestion functions ───────────────────────────

def ingest_movies(db: Session, csv_path: Path) -> tuple[int, int]:
    """
    Load movies.csv into the movies table.

    Expected columns: movieId, title, genres

    Args:
        db: Active SQLAlchemy session.
        csv_path: Path to movies.csv.

    Returns:
        Tuple of (rows_inserted_or_updated, rows_skipped).
    """
    if not csv_path.exists():
        raise FileNotFoundError(f"movies.csv not found at {csv_path}")

    inserted = 0
    skipped = 0

    try:
        with csv_path.open(newline="", encoding="utf-8") as fh:
            reader = csv.DictReader(fh)
            batch: list[dict] = []

            for row_num, row in enumerate(reader, start=2):  # row 1 is header
                movie_id = _safe_int(row.get("movieId", ""), "movieId", row_num)
                title = (row.get("title") or "").strip()
                genres = (row.get("genres") or "").strip()

                if movie_id is None or not title:
                    logger.warning("Row %d: missing movieId or title — skipping", row_num)
                    skipped += 1
                    continue

                batch.append({
                    "id": movie_id,
                    "title": title,
                    "genres": genres if genres not in ("", "(no genres listed)") else None,
                    "tags_text": "",
                    "rating_count": 0,
                    "average_rating": 0.0,
                })

                if len(batch) >= 1000:
                    _upsert_movies(db, batch)
                    inserted += len(batch)
                    batch.clear()

            if batch:
                _upsert_movies(db, batch)
                inserted += len(batch)

        db.commit()
        logger.info("Movies ingestion complete: %d upserted, %d skipped", inserted, skipped)

    except Exception as exc:
        db.rollback()
        logger.error("Movies ingestion failed: %s", exc)
        raise

    return inserted, skipped


def _upsert_movies(db: Session, batch: list[dict]) -> None:
    """
    Upsert a batch of movie records (insert or update on conflict).

    Args:
        db: Active session.
        batch: List of movie dicts matching ORM column names.
    """
    stmt = sqlite_insert(Movie).values(batch)
    stmt = stmt.on_conflict_do_update(
        index_elements=["id"],
        set_={
            "title": stmt.excluded.title,
            "genres": stmt.excluded.genres,
        },
    )
    db.execute(stmt)


def ingest_ratings(db: Session, csv_path: Path) -> tuple[int, int]:
    """
    Load ratings.csv into the ratings table.

    Expected columns: userId, movieId, rating, timestamp

    Args:
        db: Active SQLAlchemy session.
        csv_path: Path to ratings.csv.

    Returns:
        Tuple of (rows_inserted_or_updated, rows_skipped).
    """
    if not csv_path.exists():
        raise FileNotFoundError(f"ratings.csv not found at {csv_path}")

    inserted = 0
    skipped = 0

    try:
        with csv_path.open(newline="", encoding="utf-8") as fh:
            reader = csv.DictReader(fh)
            batch: list[dict] = []

            for row_num, row in enumerate(reader, start=2):
                user_id = _safe_int(row.get("userId", ""), "userId", row_num)
                movie_id = _safe_int(row.get("movieId", ""), "movieId", row_num)
                rating_val = _safe_float(row.get("rating", ""), "rating", row_num)
                ts = _safe_int(row.get("timestamp", "0"), "timestamp", row_num)

                if user_id is None or movie_id is None or rating_val is None:
                    skipped += 1
                    continue

                if not (0.5 <= rating_val <= 5.0):
                    logger.warning(
                        "Row %d: rating %.1f out of [0.5,5.0] — skipping", row_num, rating_val
                    )
                    skipped += 1
                    continue

                batch.append({
                    "user_id": user_id,
                    "movie_id": movie_id,
                    "rating": rating_val,
                    "timestamp": ts,
                })

                if len(batch) >= 5000:
                    _upsert_ratings(db, batch)
                    inserted += len(batch)
                    batch.clear()

            if batch:
                _upsert_ratings(db, batch)
                inserted += len(batch)

        db.commit()
        logger.info("Ratings ingestion complete: %d upserted, %d skipped", inserted, skipped)

    except Exception as exc:
        db.rollback()
        logger.error("Ratings ingestion failed: %s", exc)
        raise

    return inserted, skipped


def _upsert_ratings(db: Session, batch: list[dict]) -> None:
    """
    Upsert a batch of rating records.

    Args:
        db: Active session.
        batch: List of rating dicts.
    """
    stmt = sqlite_insert(Rating).values(batch)
    stmt = stmt.on_conflict_do_update(
        index_elements=["user_id", "movie_id"],
        set_={"rating": stmt.excluded.rating, "timestamp": stmt.excluded.timestamp},
    )
    db.execute(stmt)


def ingest_tags(db: Session, csv_path: Path) -> tuple[int, int]:
    """
    Load tags.csv into the tags table.

    Expected columns: userId, movieId, tag, timestamp
    Skips rows with missing userId, movieId, or empty tags.

    Args:
        db: Active SQLAlchemy session.
        csv_path: Path to tags.csv.

    Returns:
        Tuple of (rows_inserted, rows_skipped).
    """
    if not csv_path.exists():
        raise FileNotFoundError(f"tags.csv not found at {csv_path}")

    inserted = 0
    skipped = 0

    try:
        with csv_path.open(newline="", encoding="utf-8") as fh:
            reader = csv.DictReader(fh)
            batch: list[dict] = []

            for row_num, row in enumerate(reader, start=2):
                user_id = _safe_int(row.get("userId", ""), "userId", row_num)
                movie_id = _safe_int(row.get("movieId", ""), "movieId", row_num)
                tag = (row.get("tag") or "").strip()
                ts = _safe_int(row.get("timestamp", "0"), "timestamp", row_num)

                if user_id is None or movie_id is None or not tag:
                    skipped += 1
                    continue

                batch.append({
                    "user_id": user_id,
                    "movie_id": movie_id,
                    "tag": tag[:256],
                    "timestamp": ts,
                })

                if len(batch) >= 2000:
                    db.bulk_insert_mappings(Tag, batch)  # type: ignore[arg-type]
                    inserted += len(batch)
                    batch.clear()

            if batch:
                db.bulk_insert_mappings(Tag, batch)  # type: ignore[arg-type]
                inserted += len(batch)

        db.commit()
        logger.info("Tags ingestion complete: %d inserted, %d skipped", inserted, skipped)

    except Exception as exc:
        db.rollback()
        logger.error("Tags ingestion failed: %s", exc)
        raise

    return inserted, skipped


def update_tags_text(db: Session) -> int:
    """
    Denormalize tag text into movies.tags_text for TF-IDF vectorization.

    Concatenates all tags per movie into a single space-separated string.

    Args:
        db: Active SQLAlchemy session.

    Returns:
        Number of movies updated.
    """
    try:
        tags_by_movie: dict[int, list[str]] = {}
        for tag in db.query(Tag).all():
            tags_by_movie.setdefault(tag.movie_id, []).append(tag.tag)

        count = 0
        for movie_id, tag_list in tags_by_movie.items():
            movie = db.get(Movie, movie_id)
            if movie:
                movie.tags_text = " ".join(tag_list)
                count += 1

        db.commit()
        logger.info("Updated tags_text for %d movies", count)
        return count

    except Exception as exc:
        db.rollback()
        logger.error("update_tags_text failed: %s", exc)
        raise


def update_movie_stats(db: Session) -> int:
    """
    Recompute rating_count and average_rating for all movies from the ratings table.

    Args:
        db: Active SQLAlchemy session.

    Returns:
        Number of movies updated.
    """
    try:
        results = (
            db.query(
                Rating.movie_id,
                sqlfunc.count(Rating.id).label("cnt"),
                sqlfunc.avg(Rating.rating).label("avg"),
            )
            .group_by(Rating.movie_id)
            .all()
        )

        count = 0
        for row in results:
            movie = db.get(Movie, row.movie_id)
            if movie:
                movie.rating_count = row.cnt
                movie.average_rating = round(float(row.avg), 4)
                count += 1

        db.commit()
        logger.info("Updated stats for %d movies", count)
        return count

    except Exception as exc:
        db.rollback()
        logger.error("update_movie_stats failed: %s", exc)
        raise
