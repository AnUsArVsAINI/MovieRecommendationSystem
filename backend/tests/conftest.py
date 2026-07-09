"""
Shared pytest fixtures for the Movie Recommendation Engine test suite.

Uses an in-memory SQLite database and a small synthetic dataset so
tests run fast and without requiring the full MovieLens data.
"""

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session

from app.database import Base
from app.models import Movie, Rating, Tag
from app.config import settings


# ──────────────────────────── DB fixtures ────────────────────────────

@pytest.fixture(scope="session")
def engine():
    """Create an in-memory SQLite engine for the entire test session."""
    eng = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(bind=eng)
    yield eng
    Base.metadata.drop_all(bind=eng)


@pytest.fixture(scope="session")
def db_session(engine) -> Session:
    """
    Provide a session-scoped database session with synthetic test data.

    Populates:
        - 10 movies spanning several genres
        - 20 ratings from 3 users
        - Tags for selected movies
    """
    SessionFactory = sessionmaker(bind=engine)
    session = SessionFactory()

    # ── Movies ────────────────────────────────────────────────────────
    movies = [
        Movie(id=1,  title="The Matrix (1999)",          genres="Action|Sci-Fi|Thriller",       tags_text="cyberpunk dystopia simulation",   rating_count=3, average_rating=4.5),
        Movie(id=2,  title="Inception (2010)",            genres="Action|Sci-Fi|Thriller",       tags_text="dreams mind-bending heist",       rating_count=2, average_rating=4.3),
        Movie(id=3,  title="Interstellar (2014)",         genres="Adventure|Drama|Sci-Fi",       tags_text="space time travel wormhole",      rating_count=3, average_rating=4.7),
        Movie(id=4,  title="The Dark Knight (2008)",      genres="Action|Crime|Drama|Thriller",  tags_text="batman joker superhero",          rating_count=3, average_rating=4.8),
        Movie(id=5,  title="Pulp Fiction (1994)",         genres="Crime|Drama|Thriller",         tags_text="nonlinear crime violence",        rating_count=2, average_rating=4.6),
        Movie(id=6,  title="The Godfather (1972)",        genres="Crime|Drama",                  tags_text="mafia family power",              rating_count=2, average_rating=4.9),
        Movie(id=7,  title="Toy Story (1995)",            genres="Animation|Children|Comedy",    tags_text="toys pixar childhood",            rating_count=2, average_rating=4.2),
        Movie(id=8,  title="Finding Nemo (2003)",         genres="Animation|Children|Comedy",    tags_text="fish ocean pixar",                rating_count=1, average_rating=4.0),
        Movie(id=9,  title="Gravity (2013)",              genres="Drama|Sci-Fi|Thriller",        tags_text="space survival astronaut",        rating_count=1, average_rating=3.8),
        Movie(id=10, title="The Shawshank Redemption (1994)", genres="Drama",                   tags_text="prison hope redemption",          rating_count=2, average_rating=4.9),
    ]
    session.bulk_save_objects(movies)

    # ── Ratings ───────────────────────────────────────────────────────
    ratings = [
        # User 1: Loves sci-fi and thrillers
        Rating(user_id=1, movie_id=1, rating=5.0),
        Rating(user_id=1, movie_id=2, rating=4.5),
        Rating(user_id=1, movie_id=3, rating=4.5),
        Rating(user_id=1, movie_id=4, rating=4.0),
        Rating(user_id=1, movie_id=9, rating=3.5),
        # User 2: Likes action and crime
        Rating(user_id=2, movie_id=1, rating=4.0),
        Rating(user_id=2, movie_id=4, rating=5.0),
        Rating(user_id=2, movie_id=5, rating=5.0),
        Rating(user_id=2, movie_id=6, rating=4.5),
        Rating(user_id=2, movie_id=2, rating=3.5),
        # User 3: Prefers animation and drama
        Rating(user_id=3, movie_id=7, rating=4.5),
        Rating(user_id=3, movie_id=8, rating=4.0),
        Rating(user_id=3, movie_id=10, rating=5.0),
        Rating(user_id=3, movie_id=6, rating=4.5),
        Rating(user_id=3, movie_id=3, rating=4.0),
    ]
    session.bulk_save_objects(ratings)
    session.commit()

    yield session
    session.close()
