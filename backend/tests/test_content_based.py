"""
Unit tests for the content-based recommendation service.

Tests TF-IDF model building, similarity computation, and edge cases.
"""

import pytest
from sqlalchemy.orm import Session

from app.services import content_based


@pytest.fixture(autouse=True)
def build_model(db_session: Session):
    """Build the content model from the test database before each test."""
    content_based.build_content_model(db_session)


class TestBuildContentModel:
    """Tests for build_content_model()."""

    def test_model_populated(self, db_session: Session):
        """Model should have 10 movies after build."""
        model = content_based.get_model()
        assert len(model.movie_ids) == 10

    def test_tfidf_matrix_shape(self, db_session: Session):
        """TF-IDF matrix rows should equal movie count."""
        model = content_based.get_model()
        assert model.tfidf_matrix is not None
        assert model.tfidf_matrix.shape[0] == 10

    def test_id_to_index_complete(self, db_session: Session):
        """Every movie ID should be in the id_to_index mapping."""
        model = content_based.get_model()
        for mid in range(1, 11):
            assert mid in model.id_to_index


class TestGetSimilarMovies:
    """Tests for get_similar_movies()."""

    def test_returns_top_n_results(self, db_session: Session):
        """Should return at most top_n results."""
        results = content_based.get_similar_movies(movie_id=1, top_n=5)
        assert len(results) <= 5

    def test_source_movie_excluded(self, db_session: Session):
        """The source movie should not appear in its own recommendations."""
        results = content_based.get_similar_movies(movie_id=1, top_n=10)
        returned_ids = [mid for mid, _ in results]
        assert 1 not in returned_ids

    def test_scores_in_valid_range(self, db_session: Session):
        """All cosine similarity scores should be in [0, 1]."""
        results = content_based.get_similar_movies(movie_id=1, top_n=10)
        for _, score in results:
            assert 0.0 <= score <= 1.0, f"Score {score} out of [0,1]"

    def test_scores_descending(self, db_session: Session):
        """Results should be sorted by score descending."""
        results = content_based.get_similar_movies(movie_id=1, top_n=10)
        scores = [s for _, s in results]
        assert scores == sorted(scores, reverse=True)

    def test_sci_fi_movies_cluster(self, db_session: Session):
        """Sci-Fi movies (1,2,3,9) should be more similar to each other."""
        results = content_based.get_similar_movies(movie_id=1, top_n=5)
        returned_ids = [mid for mid, _ in results]
        # At least one of the other Sci-Fi movies should appear in top-5
        scifi_ids = {2, 3, 9}
        assert scifi_ids & set(returned_ids), "Expected at least one Sci-Fi movie in top-5"

    def test_invalid_movie_id_raises(self, db_session: Session):
        """Should raise ValueError for unknown movie ID."""
        with pytest.raises(ValueError, match="not found in content model"):
            content_based.get_similar_movies(movie_id=9999, top_n=5)

    def test_model_not_built_raises(self, db_session: Session):
        """Should raise RuntimeError when model has no matrix."""
        import app.services.content_based as cb_module
        original = cb_module._model
        cb_module._model = cb_module.ContentModel()  # empty model
        try:
            with pytest.raises(RuntimeError, match="Content model not built"):
                content_based.get_similar_movies(movie_id=1, top_n=5)
        finally:
            cb_module._model = original  # restore

    def test_animation_movies_cluster(self, db_session: Session):
        """Animation movies (7, 8) should be similar to each other."""
        results = content_based.get_similar_movies(movie_id=7, top_n=5)
        returned_ids = [mid for mid, _ in results]
        assert 8 in returned_ids, "Finding Nemo should be similar to Toy Story"
