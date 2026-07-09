import { useState, useEffect, useCallback } from 'react';
import SearchBar from '../components/SearchBar';
import MovieCard from '../components/MovieCard';
import RecommendationsSection from '../components/RecommendationsSection';
import { searchMovies, getUserRecommendations, submitRating } from '../api/client';

const DEFAULT_USER_ID = 1;

/**
 * Home page — search bar, search results, and personalized recommendations.
 */
export default function Home() {
  const [userId] = useState(DEFAULT_USER_ID);
  const [searchResults, setSearchResults] = useState([]);
  const [searchQuery, setSearchQuery] = useState('');
  const [searchLoading, setSearchLoading] = useState(false);
  const [searchError, setSearchError] = useState('');

  const [recommendations, setRecommendations] = useState([]);
  const [recsStrategy, setRecsStrategy] = useState('');
  const [recsLoading, setRecsLoading] = useState(true);
  const [recsError, setRecsError] = useState('');

  // Load personalized recommendations on mount
  useEffect(() => {
    const load = async () => {
      setRecsLoading(true);
      setRecsError('');
      try {
        const data = await getUserRecommendations(userId, 10);
        setRecommendations(data.recommendations);
        setRecsStrategy(data.strategy);
      } catch (err) {
        setRecsError(err.message);
      } finally {
        setRecsLoading(false);
      }
    };
    load();
  }, [userId]);

  const handleSearch = useCallback(async (query) => {
    setSearchQuery(query);
    setSearchLoading(true);
    setSearchError('');
    setSearchResults([]);
    try {
      const data = await searchMovies(query, 20);
      setSearchResults(data.results);
    } catch (err) {
      setSearchError(err.message);
    } finally {
      setSearchLoading(false);
    }
  }, []);

  const handleRate = useCallback(async (movieId, rating) => {
    await submitRating(userId, movieId, rating);
  }, [userId]);

  return (
    <div className="min-h-screen">
      {/* ── Hero ── */}
      <section className="relative py-20 px-4 text-center overflow-hidden">
        {/* Background glow */}
        <div className="absolute inset-0 pointer-events-none">
          <div className="absolute top-0 left-1/2 -translate-x-1/2 w-[600px] h-[300px]
                          bg-brand-600 opacity-10 rounded-full blur-3xl" />
        </div>

        <div className="relative z-10 max-w-4xl mx-auto">
          {/* Badge */}
          <div className="inline-flex items-center gap-2 badge bg-brand-900 text-brand-300 border border-brand-800 mb-6 px-4 py-1.5">
            <span className="w-2 h-2 rounded-full bg-brand-400 animate-pulse-slow" />
            AI-Powered Recommendations
          </div>

          <h1 className="text-5xl sm:text-6xl font-extrabold text-white mb-4 leading-tight">
            Discover Your Next
            <span className="block bg-brand-gradient bg-clip-text text-transparent">
              Favourite Film
            </span>
          </h1>
          <p className="text-gray-400 text-lg mb-10 max-w-xl mx-auto">
            Powered by TF-IDF content matching and collaborative filtering
            on 100,000+ real MovieLens ratings.
          </p>

          <SearchBar onSearch={handleSearch} isLoading={searchLoading} />
        </div>
      </section>

      {/* ── Main content ── */}
      <main className="max-w-7xl mx-auto px-4 pb-20 space-y-16">

        {/* ── Search Results ── */}
        {(searchQuery || searchLoading) && (
          <section className="animate-slide-up">
            <h2 className="section-title">
              <span>🔍</span>
              <span>
                {searchLoading ? 'Searching…' : `Results for "${searchQuery}"`}
              </span>
              {!searchLoading && searchResults.length > 0 && (
                <span className="text-sm text-gray-400 font-normal ml-2">
                  ({searchResults.length} found)
                </span>
              )}
            </h2>

            {searchError && (
              <div className="bg-rose-950 border border-rose-800 rounded-xl p-4 text-rose-300 text-sm mb-6">
                ⚠ {searchError}
              </div>
            )}

            {!searchLoading && searchResults.length === 0 && !searchError && (
              <div className="text-center py-12 text-gray-500">
                <div className="text-4xl mb-3">🎬</div>
                <p>No movies found for <em>"{searchQuery}"</em>. Try a different title.</p>
              </div>
            )}

            {searchLoading ? (
              <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5 gap-4">
                {Array.from({ length: 5 }).map((_, i) => (
                  <div key={i} className="card h-72 animate-pulse">
                    <div className="h-48 bg-surface-600 rounded-t-2xl" />
                    <div className="p-4 space-y-2">
                      <div className="h-3 bg-surface-600 rounded w-3/4" />
                      <div className="h-3 bg-surface-600 rounded w-1/2" />
                    </div>
                  </div>
                ))}
              </div>
            ) : (
              <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5 gap-4">
                {searchResults.map((movie) => (
                  <MovieCard
                    key={movie.id}
                    movie={movie}
                    score={movie.score / 100}
                    onRate={handleRate}
                  />
                ))}
              </div>
            )}
          </section>
        )}

        {/* ── Recommendations ── */}
        {recsError && (
          <div className="bg-rose-950 border border-rose-800 rounded-xl p-4 text-rose-300 text-sm">
            ⚠ Could not load recommendations: {recsError}
            <br />
            <span className="text-gray-500 text-xs">
              Make sure the backend is running and data has been ingested.
            </span>
          </div>
        )}

        <RecommendationsSection
          recommendations={recommendations}
          strategy={recsStrategy}
          title="Recommended For You"
          isLoading={recsLoading}
          onRate={handleRate}
        />
      </main>
    </div>
  );
}
