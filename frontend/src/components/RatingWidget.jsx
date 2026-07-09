import { useState } from 'react';
import { submitRating } from '../api/client';

/**
 * Standalone rating widget (used on movie detail page).
 *
 * @param {Object} props
 * @param {number} props.movieId - Movie to rate.
 * @param {number} props.userId - Current user ID.
 * @param {number} [props.currentRating] - Already-existing rating (0 = none).
 */
export default function RatingWidget({ movieId, userId, currentRating = 0 }) {
  const [hovered, setHovered] = useState(0);
  const [selected, setSelected] = useState(currentRating);
  const [status, setStatus] = useState('idle'); // idle | loading | success | error
  const [message, setMessage] = useState('');

  const handleRate = async (star) => {
    setSelected(star);
    setStatus('loading');
    try {
      const result = await submitRating(userId, movieId, star);
      setStatus('success');
      setMessage(result.updated ? `Updated your rating to ${star}★` : `Rated ${star}★ — thanks!`);
    } catch (err) {
      setStatus('error');
      setMessage(err.message);
      // Revert on error
      setSelected(currentRating);
    }
  };

  return (
    <div className="bg-surface-700 border border-surface-600 rounded-2xl p-5">
      <h3 className="text-sm font-semibold text-gray-400 mb-3 uppercase tracking-wide">
        Your Rating
      </h3>

      <div className="flex items-center gap-1 mb-3">
        {[1, 2, 3, 4, 5].map((star) => (
          <button
            key={star}
            id={`detail-rate-star-${star}`}
            className={`text-3xl transition-all duration-150 select-none cursor-pointer
              ${star <= (hovered || selected) ? 'text-amber-400 scale-110' : 'text-gray-600'}
              hover:scale-125`}
            onMouseEnter={() => setHovered(star)}
            onMouseLeave={() => setHovered(0)}
            onClick={() => handleRate(star)}
            disabled={status === 'loading'}
            aria-label={`Rate ${star} star${star > 1 ? 's' : ''}`}
          >
            ★
          </button>
        ))}
        {selected > 0 && (
          <span className="ml-2 text-amber-400 font-bold text-lg">{selected}.0</span>
        )}
      </div>

      {status === 'loading' && (
        <p className="text-xs text-gray-400 flex items-center gap-1">
          <svg className="w-3 h-3 animate-spin" fill="none" viewBox="0 0 24 24">
            <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
            <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
          </svg>
          Saving…
        </p>
      )}
      {status === 'success' && (
        <p className="text-xs text-emerald-400 font-medium">✓ {message}</p>
      )}
      {status === 'error' && (
        <p className="text-xs text-rose-400">✗ {message}</p>
      )}

      <p className="text-xs text-gray-500 mt-2">
        Ratings improve your future recommendations.
      </p>
    </div>
  );
}
