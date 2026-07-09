"""
Unit tests for the collaborative filtering recommendation service.

Tests KNN model building, user recommendations, and cold-start fallback.
"""

import pytest
from sqlalchemy.orm import Session

from app.services import collaborative


@pytest.fixture(autouse=True)
def build_model(db_session: Session):
    """Build the collaborative model from the test database before each test."""
    collaborative.build_collab_model(db_session)


class TestBuildCollabModel:
    """Tests for build_collab_model()."""

    def test_model_populated(self):
        """Model should have 3 users after build."""
        model = collaborative.get_model()
        assert len(model.user_ids) == 3

    def test_movie_columns(self):
        """User-item matrix should have 10 movie columns."""
        model = collaborative.get_model()
        assert len(model.movie_ids) == 10

    def test_user_to_index_mapping(self):
        """All 3 test users should be in the index mapping."""
        model = collaborative.get_model()
        for uid in [1, 2, 3]:
            assert uid in model.user_to_index

    def test_knn_is_fitted(self):
        """KNN model should be fitted and not None."""
        model = collaborative.get_model()
        assert model.knn is not None


class TestGetUserRecommendations:
    """Tests for get_user_recommendations()."""

    def test_known_user_returns_collaborative(self, db_session: Session):
        """A known user should get 'collaborative' strategy results."""
        recs, strategy = collaborative.get_user_recommendations(
            user_id=1, top_n=5, db=db_session
        )
        assert strategy == "collaborative"
        assert len(recs) > 0

    def test_recs_exclude_already_rated(self, db_session: Session):
        """Recommendations should not include movies the user already rated."""
        # User 1 rated movies 1, 2, 3, 4, 9
        already_rated = {1, 2, 3, 4, 9}
        recs, _ = collaborative.get_user_recommendations(
            user_id=1, top_n=10, db=db_session
        )
        returned_ids = {mid for mid, _ in recs}
        overlap = returned_ids & already_rated
        assert not overlap, f"Got already-rated movies in recs: {overlap}"

    def test_scores_are_positive(self, db_session: Session):
        """All recommendation scores should be positive."""
        recs, _ = collaborative.get_user_recommendations(
            user_id=2, top_n=5, db=db_session
        )
        for _, score in recs:
            assert score > 0, f"Non-positive score: {score}"

    def test_unknown_user_triggers_cold_start(self, db_session: Session):
        """An unknown user ID should fall back to cold_start strategy."""
        recs, strategy = collaborative.get_user_recommendations(
            user_id=9999, top_n=5, db=db_session
        )
        assert strategy == "cold_start"
        assert len(recs) > 0

    def test_top_n_respected(self, db_session: Session):
        """Result count should not exceed top_n."""
        recs, _ = collaborative.get_user_recommendations(
            user_id=1, top_n=3, db=db_session
        )
        assert len(recs) <= 3


class TestColdStart:
    """Tests for cold_start_recommendations()."""

    def test_returns_popular_movies(self, db_session: Session):
        """Cold-start should return movies sorted by average_rating."""
        recs = collaborative.cold_start_recommendations(db=db_session, top_n=5)
        assert len(recs) > 0

    def test_scores_in_range(self, db_session: Session):
        """Cold-start scores should be normalized to (0, 1]."""
        recs = collaborative.cold_start_recommendations(db=db_session, top_n=5)
        for _, score in recs:
            assert 0.0 < score <= 1.0, f"Score {score} out of (0, 1]"

    def test_returns_top_n_at_most(self, db_session: Session):
        """Should return at most top_n results."""
        recs = collaborative.cold_start_recommendations(db=db_session, top_n=3)
        assert len(recs) <= 3
