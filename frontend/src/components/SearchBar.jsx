import { useState } from 'react';

/**
 * SearchBar component with debounced input and loading state.
 *
 * @param {Object} props
 * @param {function} props.onSearch - Callback(query) when the user submits a search.
 * @param {boolean} props.isLoading - Whether a search is in progress.
 */
export default function SearchBar({ onSearch, isLoading = false }) {
  const [query, setQuery] = useState('');

  const handleSubmit = (e) => {
    e.preventDefault();
    const trimmed = query.trim();
    if (trimmed) onSearch(trimmed);
  };

  return (
    <form onSubmit={handleSubmit} className="relative w-full max-w-2xl mx-auto">
      <div className="relative flex items-center">
        {/* Search icon */}
        <span className="absolute left-4 text-gray-400 pointer-events-none">
          <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2}
              d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z" />
          </svg>
        </span>

        <input
          id="movie-search-input"
          type="text"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Search movies… (e.g. 'Inception', 'dark knigt')"
          className="input pl-12 pr-36 text-base"
          autoComplete="off"
          disabled={isLoading}
        />

        <button
          id="movie-search-button"
          type="submit"
          disabled={!query.trim() || isLoading}
          className="btn-primary absolute right-2 py-2 px-5"
        >
          {isLoading ? (
            <span className="flex items-center gap-2">
              <svg className="w-4 h-4 animate-spin" fill="none" viewBox="0 0 24 24">
                <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
                <path className="opacity-75" fill="currentColor"
                  d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
              </svg>
              Searching
            </span>
          ) : 'Search'}
        </button>
      </div>
    </form>
  );
}
