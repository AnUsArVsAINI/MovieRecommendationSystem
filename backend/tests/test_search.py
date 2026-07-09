"""
Unit tests for the fuzzy search service.
"""

import pytest
from sqlalchemy.orm import Session

from app.services import search as search_service


@pytest.fixture(autouse=True)
def build_index(db_session: Session):
    """Build the search index before each test."""
    search_service.build_search_index(db_session)


class TestBuildSearchIndex:
    """Tests for build_search_index()."""

    def test_index_size(self):
        """Index should contain all 10 test movies."""
        assert search_service.get_index_size() == 10


class TestSearchMovies:
    """Tests for search_movies()."""

    def test_exact_title_match(self):
        """Exact title should score at or near 100."""
        results = search_service.search_movies("The Matrix", score_cutoff=0)
        assert len(results) > 0
        best_id, best_title, best_score = results[0]
        assert "Matrix" in best_title
        assert best_score >= 80.0

    def test_partial_match(self):
        """Partial title ('Inception') should still find the movie."""
        results = search_service.search_movies("Inception", score_cutoff=40)
        titles = [t for _, t, _ in results]
        assert any("Inception" in t for t in titles)

    def test_typo_tolerance(self):
        """Minor typo ('Matri') should still find The Matrix."""
        results = search_service.search_movies("Matri", score_cutoff=30)
        titles = [t for _, t, _ in results]
        assert any("Matrix" in t for t in titles), f"Got titles: {titles}"

    def test_empty_query_raises(self):
        """Empty query should raise ValueError."""
        with pytest.raises(ValueError, match="must not be empty"):
            search_service.search_movies("")

    def test_whitespace_only_raises(self):
        """Whitespace-only query should also raise ValueError."""
        with pytest.raises(ValueError, match="must not be empty"):
            search_service.search_movies("   ")

    def test_top_n_respected(self):
        """Result count should not exceed top_n."""
        results = search_service.search_movies("the", top_n=2, score_cutoff=0)
        assert len(results) <= 2

    def test_returns_correct_types(self):
        """Each result should be a tuple of (int, str, float)."""
        results = search_service.search_movies("toy story", score_cutoff=0)
        for movie_id, title, score in results:
            assert isinstance(movie_id, int)
            assert isinstance(title, str)
            assert isinstance(score, float)

    def test_no_results_for_nonsense(self):
        """Nonsense query should return an empty list (not an error)."""
        results = search_service.search_movies("xyzzy_not_a_movie_1234", score_cutoff=90)
        assert results == []

    def test_case_insensitive(self):
        """Search should be case-insensitive."""
        lower = search_service.search_movies("toy story", score_cutoff=40)
        upper = search_service.search_movies("TOY STORY", score_cutoff=40)
        assert len(lower) > 0
        assert len(upper) > 0
        # Both should find Toy Story
        lower_ids = {mid for mid, _, _ in lower}
        upper_ids = {mid for mid, _, _ in upper}
        assert lower_ids & upper_ids, "Case-insensitive search returned different movies"
