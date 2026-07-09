"""
Application configuration using pydantic-settings.

All settings can be overridden via environment variables or a .env file.
"""

from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Central configuration for the Movie Recommendation Engine."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # --------------- Database ---------------
    database_url: str = "sqlite:///./movie_rec.db"

    # --------------- Data paths ---------------
    data_dir: Path = Path(__file__).resolve().parent.parent.parent / "data"

    @property
    def movies_csv(self) -> Path:
        """Absolute path to movies.csv."""
        return self.data_dir / "movies.csv"

    @property
    def ratings_csv(self) -> Path:
        """Absolute path to ratings.csv."""
        return self.data_dir / "ratings.csv"

    @property
    def tags_csv(self) -> Path:
        """Absolute path to tags.csv."""
        return self.data_dir / "tags.csv"

    # --------------- Recommendation settings ---------------
    content_top_n: int = 20
    collab_top_n: int = 20
    hybrid_alpha: float = 0.5          # 0 = pure collaborative, 1 = pure content
    collab_n_neighbors: int = 20
    cold_start_min_ratings: int = 20   # min ratings a movie must have to appear in cold-start

    # --------------- Search ---------------
    search_top_n: int = 20
    fuzzy_score_cutoff: int = 40       # rapidfuzz score threshold (0-100)

    # --------------- Optional integrations ---------------
    tmdb_api_key: str = ""             # leave empty to use placeholder posters


settings = Settings()
