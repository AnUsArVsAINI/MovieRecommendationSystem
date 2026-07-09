"""
Unit tests specifically for the cold-start fallback behavior.

Verifies that new/unknown users get sensible popularity-based recommendations
instead of errors.
"""

import pytest
from sqlalchemy.orm import Session

from app.services import collaborative, content_based, hybrid as hybrid_service


@pytest.fixture(autouse=True)
def build_models(db_session: Session):
    """Build all models before tests."""
    collaborative.build_collab_model(db_session)
    content_based.build_content_model(db_session)


class TestColdStartFallback:
    """Verify cold-start behavior for users with no ratings."""

    def test_new_user_gets_recommendations(self, db_session: Session):
        """A brand-new user (ID 9999) should receive recommendations, not an error."""
        recs, strategy = collaborative.get_user_recommendations(
            user_id=9999, top_n=5, db=db_session
        )
        assert strategy == "cold_start", f"Expected cold_start, got {strategy}"
        assert len(recs) > 0, "Cold-start returned no recommendations"

    def test_cold_start_movies_have_minimum_ratings(self, db_session: Session):
        """
        Cold-start should prefer movies with sufficient rating counts.
        In the test DB, all movies have at least 1 rating and the threshold is
        overridden to 1 for this test.
        """
        import app.config as cfg_module
        original = cfg_module.settings.cold_start_min_ratings
        cfg_module.settings.cold_start_min_ratings = 1
        try:
            recs = collaborative.cold_start_recommendations(db=db_session, top_n=10)
            assert len(recs) > 0
        finally:
            cfg_module.settings.cold_start_min_ratings = original

    def test_cold_start_scores_normalized(self, db_session: Session):
        """Scores should be between 0 and 1 (normalized from 0-5 scale)."""
        import app.config as cfg_module
        original = cfg_module.settings.cold_start_min_ratings
        cfg_module.settings.cold_start_min_ratings = 1
        try:
            recs = collaborative.cold_start_recommendations(db=db_session, top_n=5)
            for _, score in recs:
                assert 0.0 <= score <= 1.0, f"Score {score} out of [0, 1]"
        finally:
            cfg_module.settings.cold_start_min_ratings = original

    def test_hybrid_cold_start_user(self, db_session: Session):
        """Hybrid endpoint should also gracefully handle unknown users."""
        recs, strategy = hybrid_service.get_hybrid_recommendations(
            user_id=8888, top_n=5, db=db_session
        )
        assert strategy in ("cold_start", "collaborative", "hybrid")
        # Should not raise an exception

    def test_cold_start_without_db_returns_empty(self):
        """When no DB is passed and user is unknown, return empty list."""
        recs, strategy = collaborative.get_user_recommendations(
            user_id=7777, top_n=5, db=None
        )
        assert recs == []
        assert strategy == "cold_start"
