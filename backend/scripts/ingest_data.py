#!/usr/bin/env python3
"""
CLI script to ingest MovieLens CSV data into the database.

Usage:
    python scripts/ingest_data.py

The script reads CSV paths from the app config (DATA_DIR env var or default).
Run this once after downloading the ml-latest-small dataset.
"""

import sys
import logging
from pathlib import Path

# Allow running from the backend/ directory
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import settings
from app.database import create_tables, SessionLocal
from app.services.ingest import (
    ingest_movies,
    ingest_ratings,
    ingest_tags,
    update_tags_text,
    update_movie_stats,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
)
logger = logging.getLogger("ingest_data")


def run() -> None:
    """
    Execute the full ingestion pipeline.

    Steps:
        1. Create database tables.
        2. Ingest movies.csv → movies table.
        3. Ingest ratings.csv → ratings table.
        4. Ingest tags.csv → tags table.
        5. Denormalize tags into movies.tags_text.
        6. Compute per-movie rating statistics.
    """
    logger.info("Data directory: %s", settings.data_dir)

    for csv_file in [settings.movies_csv, settings.ratings_csv, settings.tags_csv]:
        if not csv_file.exists():
            logger.error("Required file not found: %s", csv_file)
            logger.error(
                "Please download the MovieLens ml-latest-small dataset from "
                "https://grouplens.org/datasets/movielens/latest/ and extract it "
                "into the data/ directory."
            )
            sys.exit(1)

    logger.info("Creating database tables...")
    create_tables()

    db = SessionLocal()
    try:
        logger.info("Step 1/5: Ingesting movies...")
        m_ins, m_skip = ingest_movies(db, settings.movies_csv)
        logger.info("  → %d movies upserted, %d skipped", m_ins, m_skip)

        logger.info("Step 2/5: Ingesting ratings...")
        r_ins, r_skip = ingest_ratings(db, settings.ratings_csv)
        logger.info("  → %d ratings upserted, %d skipped", r_ins, r_skip)

        logger.info("Step 3/5: Ingesting tags...")
        t_ins, t_skip = ingest_tags(db, settings.tags_csv)
        logger.info("  → %d tags inserted, %d skipped", t_ins, t_skip)

        logger.info("Step 4/5: Denormalizing tags into movies.tags_text...")
        updated = update_tags_text(db)
        logger.info("  → %d movies updated with tags", updated)

        logger.info("Step 5/5: Computing movie rating statistics...")
        stat_count = update_movie_stats(db)
        logger.info("  → %d movies had stats updated", stat_count)

        logger.info("✅ Ingestion complete!")

    except Exception as exc:
        logger.error("Ingestion failed with error: %s", exc)
        sys.exit(1)
    finally:
        db.close()


if __name__ == "__main__":
    run()
