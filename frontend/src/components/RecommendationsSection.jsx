import MovieCard from './MovieCard';

/**
 * Recommendations section with strategy badge and scrollable movie grid.
 *
 * @param {Object} props
 * @param {Array} props.recommendations - Array of recommendation items from API.
 * @param {string} props.strategy - Strategy label: 'hybrid'|'collaborative'|'cold_start'|'content'.
 * @param {string} props.title - Section heading.
 * @param {boolean} props.isLoading - Show skeleton cards when true.
 * @param {function} [props.onRate] - Callback(movieId, rating).
 */
export default function RecommendationsSection({
  recommendations = [],
  strategy = '',
  title = 'Recommended For You',
  isLoading = false,
  onRate = null,
}) {
  const strategyLabels = {
    hybrid: { label: 'Hybrid AI', color: 'badge-strategy' },
    collaborative: { label: 'Collaborative', color: 'bg-blue-900 text-blue-300 border border-blue-800 badge' },
    cold_start: { label: 'Popular Picks', color: 'bg-amber-900 text-amber-300 border border-amber-800 badge' },
    content: { label: 'Content Match', color: 'bg-teal-900 text-teal-300 border border-teal-800 badge' },
  };

  const strategyInfo = strategyLabels[strategy] || { label: strategy, color: 'badge' };

  if (isLoading) {
    return (
      <section className="w-full">
        <div className="section-title">
          <span>✨</span>
          <span>{title}</span>
        </div>
        <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5 gap-4">
          {Array.from({ length: 10 }).map((_, i) => (
            <div key={i} className="card h-72 animate-pulse">
              <div className="h-48 bg-surface-600 rounded-t-2xl" />
              <div className="p-4 space-y-2">
                <div className="h-3 bg-surface-600 rounded w-3/4" />
                <div className="h-3 bg-surface-600 rounded w-1/2" />
              </div>
            </div>
          ))}
        </div>
      </section>
    );
  }

  if (!recommendations.length) {
    return null;
  }

  return (
    <section className="w-full animate-slide-up">
      <div className="flex items-center gap-3 mb-6">
        <h2 className="text-2xl font-bold text-white flex items-center gap-2">
          <span>✨</span>
          <span>{title}</span>
        </h2>
        {strategy && (
          <span className={strategyInfo.color}>{strategyInfo.label}</span>
        )}
      </div>

      <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5 gap-4">
        {recommendations.map((movie) => (
          <MovieCard
            key={movie.id}
            movie={movie}
            score={movie.score}
            onRate={onRate}
          />
        ))}
      </div>
    </section>
  );
}
