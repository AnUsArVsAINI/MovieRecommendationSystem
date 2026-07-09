import { useState } from 'react';
import { Link } from 'react-router-dom';

/**
 * Movie card component displaying movie info, genres, rating, and a rate widget.
 * Shows TMDb poster image when available, falls back to gradient placeholder.
 *
 * @param {Object} props
 * @param {Object} props.movie - Movie object from API (may include poster_url).
 * @param {number} [props.score] - Optional recommendation/search score (0-1).
 * @param {function} [props.onRate] - Callback(movieId, rating) when user rates.
 */
export default function MovieCard({ movie, score = null, onRate = null }) {
  const [hoverRating, setHoverRating] = useState(0);
  const [userRating, setUserRating] = useState(0);
  const [rated, setRated] = useState(false);
  const [imgError, setImgError] = useState(false);  // poster load failure → show placeholder

  const genres = movie.genres
    ? movie.genres.split('|').slice(0, 3)
    : [];

  const handleRate = async (rating) => {
    setUserRating(rating);
    setRated(true);
    if (onRate) await onRate(movie.id, rating);
  };

  // Generate a deterministic gradient for placeholder (based on movie id)
  const posterColors = [
    'from-blue-800 to-indigo-900',
    'from-violet-800 to-purple-900',
    'from-rose-800 to-pink-900',
    'from-amber-700 to-orange-900',
    'from-teal-700 to-cyan-900',
    'from-emerald-700 to-green-900',
  ];
  const colorClass = posterColors[movie.id % posterColors.length];

  // Show real poster when URL available and image hasn't errored
  const showRealPoster = movie.poster_url && !imgError;

  return (
    <div className="card flex flex-col h-full animate-fade-in">
      {/* Poster area */}
      <Link to={`/movie/${movie.id}`} className="block relative overflow-hidden rounded-t-2xl">
        {showRealPoster ? (
          /* Real TMDb poster */
          <div className="relative h-48">
            <img
              src={movie.poster_url}
              alt={`${movie.title} poster`}
              className="w-full h-48 object-cover"
              onError={() => setImgError(true)}
              loading="lazy"
            />
            {/* Subtle overlay for text readability */}
            <div className="absolute inset-0 bg-gradient-to-t from-black/20 to-transparent" />
          </div>
        ) : (
          /* Gradient placeholder */
          <div className={`bg-gradient-to-br ${colorClass} h-48 flex items-center justify-center relative`}>
            <svg className="w-16 h-16 text-white opacity-30" fill="currentColor" viewBox="0 0 24 24">
              <path d="M18 3v2h-2V3H8v2H6V3H4v18h2v-2h2v2h8v-2h2v2h2V3h-2zM8 17H6v-2h2v2zm0-4H6v-2h2v2zm0-4H6V7h2v2zm10 8h-2v-2h2v2zm0-4h-2v-2h2v2zm0-4h-2V7h2v2z"/>
            </svg>
            <span className="absolute bottom-2 right-2 text-xs text-white opacity-40 font-mono">
              #{movie.id}
            </span>
          </div>
        )}
      </Link>

      {/* Content */}
      <div className="flex flex-col flex-1 p-4 gap-3">
        {/* Title */}
        <Link
          to={`/movie/${movie.id}`}
          className="text-white font-semibold text-sm leading-snug line-clamp-2 hover:text-brand-300 transition-colors"
        >
          {movie.title}
        </Link>

        {/* Genres */}
        {genres.length > 0 && (
          <div className="flex flex-wrap gap-1">
            {genres.map((g) => (
              <span key={g} className="badge-genre">{g}</span>
            ))}
          </div>
        )}

        {/* Rating stats + match score */}
        <div className="flex items-center gap-2 text-xs text-gray-400">
          <span className="text-amber-400">★</span>
          <span className="font-medium text-gray-300">
            {movie.average_rating > 0 ? movie.average_rating.toFixed(1) : '—'}
          </span>
          <span>({movie.rating_count.toLocaleString()})</span>
          {score !== null && score > 0 && (
            <span className="badge-score ml-auto">{Math.round(score * 100)}% match</span>
          )}
        </div>

        {/* Star rating widget */}
        {onRate && (
          <div className="mt-auto pt-2 border-t border-surface-600">
            {rated ? (
              <p className="text-xs text-emerald-400 font-medium flex items-center gap-1">
                <span>✓</span> Rated {userRating}★ — thanks!
              </p>
            ) : (
              <div>
                <p className="text-xs text-gray-500 mb-1">Rate this movie:</p>
                <div className="flex gap-0.5">
                  {[1, 2, 3, 4, 5].map((star) => (
                    <button
                      key={star}
                      id={`rate-${movie.id}-star-${star}`}
                      className={`star text-lg ${star <= (hoverRating || userRating) ? 'active' : 'inactive'}`}
                      onMouseEnter={() => setHoverRating(star)}
                      onMouseLeave={() => setHoverRating(0)}
                      onClick={() => handleRate(star)}
                      aria-label={`Rate ${star} star${star > 1 ? 's' : ''}`}
                    >
                      ★
                    </button>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
