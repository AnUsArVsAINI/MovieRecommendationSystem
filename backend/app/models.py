"""
SQLAlchemy ORM models.

Designed with standard SQL column types only to be portable between
SQLite (development) and PostgreSQL (production).
"""

from datetime import datetime
from typing import Optional

from sqlalchemy import (
    BigInteger,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class Movie(Base):
    """Represents a movie in the MovieLens dataset."""

    __tablename__ = "movies"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    title: Mapped[str] = mapped_column(String(512), nullable=False, index=True)
    genres: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    # Denormalized: concatenated tags stored for fast TF-IDF access
    tags_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True, default="")
    # Derived popularity metrics (updated after ingestion)
    rating_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    average_rating: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    # Cached TMDb poster URL (None = not yet fetched or unavailable)
    poster_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True, default=None)
    # Cached TMDb backdrop URL (None = not yet fetched or unavailable)
    backdrop_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True, default=None)
    # Sentinel: 1 = TMDb lookup was attempted (avoids repeated API calls for missing posters)
    poster_fetched: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    ratings: Mapped[list["Rating"]] = relationship(
        "Rating", back_populates="movie", cascade="all, delete-orphan"
    )
    tags: Mapped[list["Tag"]] = relationship(
        "Tag", back_populates="movie", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<Movie id={self.id} title={self.title!r}>"


class Rating(Base):
    """A single user rating for a movie."""

    __tablename__ = "ratings"
    __table_args__ = (
        UniqueConstraint("user_id", "movie_id", name="uq_user_movie"),
        Index("ix_ratings_user_id", "user_id"),
        Index("ix_ratings_movie_id", "movie_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, nullable=False)
    movie_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("movies.id", ondelete="CASCADE"), nullable=False
    )
    rating: Mapped[float] = mapped_column(Float, nullable=False)
    timestamp: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)

    movie: Mapped["Movie"] = relationship("Movie", back_populates="ratings")

    def __repr__(self) -> str:
        return f"<Rating user={self.user_id} movie={self.movie_id} rating={self.rating}>"


class Tag(Base):
    """A user-supplied tag for a movie."""

    __tablename__ = "tags"
    __table_args__ = (
        Index("ix_tags_movie_id", "movie_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, nullable=False)
    movie_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("movies.id", ondelete="CASCADE"), nullable=False
    )
    tag: Mapped[str] = mapped_column(String(256), nullable=False)
    timestamp: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)

    movie: Mapped["Movie"] = relationship("Movie", back_populates="tags")

    def __repr__(self) -> str:
        return f"<Tag movie={self.movie_id} tag={self.tag!r}>"
