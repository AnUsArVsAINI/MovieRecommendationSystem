import { useState, useEffect } from 'react';
import { useParams, Link, useNavigate } from 'react-router-dom';
import RecommendationsSection from '../components/RecommendationsSection';
import RatingWidget from '../components/RatingWidget';
import { getSimilarMovies } from '../api/client';

const DEFAULT_USER_ID = 1;

/**
 * Movie detail page — shows full movie info, rating widget, and similar movies.
 */
export default function MovieDetail() {
  const { movieId } = useParams();
  const navigate = useNavigate();
  const numericId = parseInt(movieId, 10);

  const [similar, setSimilar] = useState([]);
  const [sourceMovie, setSourceMovie] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    if (!numericId || isNaN(numericId)) {
      setError('Invalid movie ID');
      setLoading(false);
      return;
    }

    const load = async () => {
      setLoading(true);
      setError('');
      try {
        const data = await getSimilarMovies(numericId, 10);
        setSourceMovie(data.source_movie);
        setSimilar(data.recommendations);
      } catch (err) {
        setError(err.message);
      } finally {
        setLoading(false);
      }
    };
    load();
  }, [numericId]);

  const genres = sourceMovie?.genres?.split('|') || [];

  // Deterministic poster color
  const posterColors = [
    'from-blue-800 to-indigo-900',
    'from-violet-800 to-purple-900',
    'from-rose-800 to-pink-900',
    'from-amber-700 to-orange-900',
    'from-teal-700 to-cyan-900',
    'from-emerald-700 to-green-900',
  ];
  const colorClass = posterColors[numericId % posterColors.length];

  if (error) {
    return (
      <div className="min-h-screen flex flex-col items-center justify-center gap-4 p-8">
        <div className="text-5xl">🎬</div>
        <h2 className="text-2xl font-bold text-white">Movie not found</h2>
        <p className="text-gray-400">{error}</p>
        <button onClick={() => navigate(-1)} className="btn-ghost">← Go back</button>
      </div>
    );
  }

  return (
    <div className="min-h-screen relative">
      {/* ── Background Cover (Backdrop) ── */}
      {sourceMovie?.backdrop_url && (
        <div className="absolute top-0 left-0 right-0 h-[60vh] -z-10 animate-fade-in">
          <img
            src={sourceMovie.backdrop_url}
            alt="Backdrop"
            className="w-full h-full object-cover opacity-30"
          />
          {/* Fade gradient so it blends into the rest of the page */}
          <div className="absolute inset-0 bg-gradient-to-t from-background via-background/60 to-transparent" />
        </div>
      )}

      {/* ── Movie hero ── */}
      <section className="relative pt-16 pb-12 px-4">
        <div className="max-w-5xl mx-auto">
          <Link to="/" className="btn-ghost inline-flex mb-8 text-sm">
            ← Back to Home
          </Link>

          {loading ? (
            <div className="flex gap-8 animate-pulse">
              <div className={`bg-gradient-to-br ${colorClass} w-48 h-72 rounded-2xl flex-shrink-0 opacity-50`} />
              <div className="flex-1 space-y-4 pt-4">
                <div className="h-8 bg-surface-600 rounded w-2/3" />
                <div className="h-4 bg-surface-600 rounded w-1/3" />
                <div className="h-4 bg-surface-600 rounded w-1/4" />
              </div>
            </div>
          ) : sourceMovie && (
            <div className="flex flex-col sm:flex-row gap-8">
              {/* Poster */}
              {sourceMovie.poster_url ? (
                <img
                  src={sourceMovie.poster_url}
                  alt={`${sourceMovie.title} poster`}
                  className="w-full sm:w-48 h-72 rounded-2xl flex-shrink-0 object-cover shadow-card"
                  onError={(e) => {
                    e.target.style.display = 'none';
                    e.target.nextSibling.style.display = 'flex';
                  }}
                />
              ) : null}
              <div
                className={`bg-gradient-to-br ${colorClass} w-full sm:w-48 h-72 rounded-2xl flex-shrink-0 items-center justify-center ${sourceMovie.poster_url ? 'hidden' : 'flex'}`}
              >
                <svg className="w-20 h-20 text-white opacity-30" fill="currentColor" viewBox="0 0 24 24">
                  <path d="M18 3v2h-2V3H8v2H6V3H4v18h2v-2h2v2h8v-2h2v2h2V3h-2zM8 17H6v-2h2v2zm0-4H6v-2h2v2zm0-4H6V7h2v2zm10 8h-2v-2h2v2zm0-4h-2v-2h2v2zm0-4h-2V7h2v2z"/>
                </svg>
              </div>

              {/* Info */}
              <div className="flex-1">
                <h1 className="text-3xl sm:text-4xl font-extrabold text-white mb-3">
                  {sourceMovie.title}
                </h1>

                <div className="flex flex-wrap gap-2 mb-4">
                  {genres.map((g) => (
                    <span key={g} className="badge-genre text-sm px-3 py-1">{g}</span>
                  ))}
                </div>

                <div className="flex items-center gap-4 text-sm text-gray-400 mb-6">
                  <span className="flex items-center gap-1">
                    <span className="text-amber-400 text-lg">★</span>
                    <span className="text-white font-bold text-xl">
                      {sourceMovie.average_rating > 0 ? sourceMovie.average_rating.toFixed(1) : '—'}
                    </span>
                  </span>
                  <span>{sourceMovie.rating_count.toLocaleString()} ratings</span>
                  <span className="text-gray-600">·</span>
                  <span>Movie ID #{sourceMovie.id}</span>
                </div>

                {/* Rating widget */}
                <div className="max-w-sm">
                  <RatingWidget
                    movieId={sourceMovie.id}
                    userId={DEFAULT_USER_ID}
                  />
                </div>
              </div>
            </div>
          )}
        </div>
      </section>

      {/* ── Similar Movies ── */}
      <section className="max-w-7xl mx-auto px-4 pb-20">
        <RecommendationsSection
          recommendations={similar}
          strategy="content"
          title="Similar Movies"
          isLoading={loading}
        />
        {!loading && similar.length === 0 && !error && (
          <div className="text-center py-12 text-gray-500">
            <p>No similar movies found. Try searching for one!</p>
          </div>
        )}
      </section>
    </div>
  );
}
