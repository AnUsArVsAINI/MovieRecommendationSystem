/**
 * API client for the Movie Recommendation Engine backend.
 * Base URL defaults to http://localhost:8000, overridable via VITE_API_URL.
 */

import axios from 'axios';

const BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000';

const api = axios.create({
  baseURL: BASE_URL,
  timeout: 15000,
  headers: { 'Content-Type': 'application/json' },
});

// ── Response interceptor for unified error handling ──
api.interceptors.response.use(
  (response) => response,
  (error) => {
    const message =
      error.response?.data?.detail ||
      error.message ||
      'An unexpected error occurred';
    return Promise.reject(new Error(message));
  }
);

/** Search movies by title (fuzzy). */
export const searchMovies = async (query, limit = 20) => {
  const { data } = await api.get('/movies/search', { params: { q: query, limit } });
  return data;
};

/** Get content-based similar movies for a given movie ID. */
export const getSimilarMovies = async (movieId, limit = 10) => {
  const { data } = await api.get(`/movies/${movieId}/similar`, { params: { limit } });
  return data;
};

/** Get hybrid recommendations for a given user ID. */
export const getUserRecommendations = async (userId, limit = 10, alpha = null, movieId = null) => {
  const params = { limit };
  if (alpha !== null) params.alpha = alpha;
  if (movieId !== null) params.movie_id = movieId;
  const { data } = await api.get(`/users/${userId}/recommendations`, { params });
  return data;
};

/** Submit or update a movie rating for a user. */
export const submitRating = async (userId, movieId, rating) => {
  const { data } = await api.post(`/users/${userId}/ratings`, { movie_id: movieId, rating });
  return data;
};

/** Health check. */
export const getHealth = async () => {
  const { data } = await api.get('/health');
  return data;
};

export default api;
