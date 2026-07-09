"""
Pydantic v2 schemas for request validation and response serialization.
"""

from typing import Optional
from pydantic import BaseModel, Field, field_validator


# ─────────────────────────── Movie schemas ───────────────────────────

class MovieBase(BaseModel):
    """Shared movie fields."""
    id: int
    title: str
    genres: Optional[str] = None
    rating_count: int = 0
    average_rating: float = 0.0
    poster_url: Optional[str] = None   # Cached TMDb poster URL; None → use placeholder
    backdrop_url: Optional[str] = None # Cached TMDb backdrop URL


class MovieResponse(MovieBase):
    """Full movie detail response."""
    tags_text: Optional[str] = None
    poster_url: Optional[str] = None   # None when no TMDB key configured

    model_config = {"from_attributes": True}


class MovieSearchResult(BaseModel):
    """Lightweight search result entry."""
    id: int
    title: str
    genres: Optional[str] = None
    average_rating: float = 0.0
    rating_count: int = 0
    score: float = Field(default=100.0, description="Fuzzy match score 0-100")
    poster_url: Optional[str] = None

    model_config = {"from_attributes": True}


class SimilarMoviesResponse(BaseModel):
    """Response for /movies/{id}/similar."""
    source_movie: MovieBase
    recommendations: list[MovieBase]


# ─────────────────────────── Rating schemas ───────────────────────────

class RatingCreate(BaseModel):
    """Payload for POST /users/{id}/ratings."""
    movie_id: int = Field(..., gt=0, description="Movie to rate")
    rating: float = Field(..., ge=0.5, le=5.0, description="Rating between 0.5 and 5.0")

    @field_validator("rating")
    @classmethod
    def round_to_half(cls, v: float) -> float:
        """MovieLens ratings are in 0.5 increments."""
        return round(v * 2) / 2


class RatingResponse(BaseModel):
    """Response after creating/updating a rating."""
    user_id: int
    movie_id: int
    rating: float
    updated: bool = Field(description="True if an existing rating was updated")

    model_config = {"from_attributes": True}


# ─────────────────────────── Recommendation schemas ───────────────────────────

class RecommendationItem(BaseModel):
    """A single recommended movie with its score."""
    id: int
    title: str
    genres: Optional[str] = None
    average_rating: float = 0.0
    rating_count: int = 0
    score: float = Field(description="Recommendation score (higher = more relevant)")
    poster_url: Optional[str] = None

    model_config = {"from_attributes": True}


class RecommendationsResponse(BaseModel):
    """Response for /users/{id}/recommendations."""
    user_id: int
    strategy: str = Field(description="'hybrid', 'content', 'collaborative', or 'cold_start'")
    recommendations: list[RecommendationItem]


# ─────────────────────────── Search schemas ───────────────────────────

class SearchResponse(BaseModel):
    """Response for /movies/search."""
    query: str
    results: list[MovieSearchResult]


# ─────────────────────────── Health schema ───────────────────────────

class HealthResponse(BaseModel):
    """Health check response."""
    status: str
    movie_count: int
    rating_count: int
