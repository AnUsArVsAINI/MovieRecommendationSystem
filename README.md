# 🎬 CineRec — Movie Recommendation Engine

A production-quality, hybrid movie recommendation system powered by **TF-IDF content-based filtering + user-based collaborative filtering** on the MovieLens dataset.

## Quick Start (2 commands after setup)

```bash
# Terminal 1 — Backend
cd backend && source venv/bin/activate && uvicorn app.main:app --reload

# Terminal 2 — Frontend
cd frontend && npm run dev
```

Open http://localhost:5173 in your browser.

---

## Full Setup Guide

### Prerequisites

- Python 3.9+ 
- Node.js 18+
- `curl` (for dataset download)

### Step 1 — Navigate to the project

```bash
cd "MOVIE RECOMMENDATION ENGINE"
```

### Step 2 — Download the MovieLens dataset

```bash
mkdir -p data
curl -L "https://files.grouplens.org/datasets/movielens/ml-latest-small.zip" -o data/ml-latest-small.zip
cd data && unzip ml-latest-small.zip && mv ml-latest-small/*.csv . && rm -rf ml-latest-small ml-latest-small.zip
cd ..
```

### Step 3 — Backend setup

```bash
cd backend

# Create virtual environment
python3 -m venv venv
source venv/bin/activate          # macOS/Linux
# venv\Scripts\activate           # Windows

# Install dependencies
pip install -r requirements.txt -r requirements-test.txt

# Ingest dataset into SQLite (run once)
python scripts/ingest_data.py

# Start the backend server
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

Backend runs at: http://localhost:8000  
API docs (Swagger UI): http://localhost:8000/docs

### Step 4 — Frontend setup

```bash
cd frontend
npm install
npm run dev
```

Frontend runs at: http://localhost:5173

### Step 5 — Run tests

```bash
cd backend
source venv/bin/activate
pytest tests/ -v
```

Expected: **38 passed** in ~2 seconds.

---

## Project Structure

```
MOVIE RECOMMENDATION ENGINE/
├── backend/
│   ├── app/
│   │   ├── main.py              # FastAPI app entry point + lifespan
│   │   ├── config.py            # Pydantic-settings (all env-overridable)
│   │   ├── database.py          # SQLAlchemy engine + session
│   │   ├── models.py            # ORM: Movie, Rating, Tag
│   │   ├── schemas.py           # Pydantic v2 request/response schemas
│   │   ├── routers/
│   │   │   ├── movies.py        # GET /movies/search, GET /movies/{id}/similar
│   │   │   └── users.py         # GET /users/{id}/recommendations, POST /users/{id}/ratings
│   │   └── services/
│   │       ├── ingest.py        # CSV to DB (idempotent, row-level error handling)
│   │       ├── content_based.py # TF-IDF + cosine similarity
│   │       ├── collaborative.py # User-based KNN + cold-start fallback
│   │       ├── hybrid.py        # Weighted blend of both methods
│   │       └── search.py        # Fuzzy title search (rapidfuzz)
│   ├── scripts/
│   │   └── ingest_data.py       # CLI ingestion entry point
│   ├── tests/                   # 38 unit tests
│   ├── requirements.txt
│   ├── requirements-test.txt
│   └── .env.example
├── frontend/
│   ├── src/
│   │   ├── api/client.js        # Axios API client
│   │   ├── components/
│   │   │   ├── SearchBar.jsx
│   │   │   ├── MovieCard.jsx
│   │   │   ├── RecommendationsSection.jsx
│   │   │   └── RatingWidget.jsx
│   │   ├── pages/
│   │   │   ├── Home.jsx
│   │   │   └── MovieDetail.jsx
│   │   └── App.jsx
│   ├── tailwind.config.js
│   └── package.json
└── data/                        # MovieLens CSV files
```

---

## API Reference

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | /health | System health + counts |
| GET | /movies/search?q=title&limit=20 | Fuzzy title search |
| GET | /movies/{id}/similar?limit=10 | Content-based similar movies |
| GET | /users/{id}/recommendations?limit=10&alpha=0.5 | Hybrid recommendations |
| POST | /users/{id}/ratings | Submit/update a rating {"movie_id": 1, "rating": 4.5} |

Full interactive docs at: http://localhost:8000/docs

---

## Algorithm Choices & Tradeoffs

### Content-Based Filtering
- **Algorithm**: TF-IDF over genres + tags per movie, cosine similarity via linear_kernel
- **Why**: Fast, no user data needed, interpretable
- **Tradeoff**: Cannot discover cross-genre surprises (serendipity problem)
- **Enhancement**: ngram_range=(1,2) captures multi-word genre phrases

### Collaborative Filtering
- **Algorithm**: User-based KNN (NearestNeighbors, cosine distance, brute-force)
- **Why**: Captures latent taste patterns; brute-force is fastest for sparse high-dim data
- **Cold start**: Top-N movies by average rating with at least 20 ratings (avoids obscure films)
- **Tradeoff**: Requires sufficient ratings; new users get popularity fallback

### Hybrid Blending
- Min-max normalize both score lists, then: score = alpha * content + (1-alpha) * collab
- Default alpha: 0.5. Configurable per-request via ?alpha= query param

### Fuzzy Search
- Library: rapidfuzz WRatio scorer with default_process (case-insensitive, strips punctuation)
- Why: Handles typos, partial matches, case differences; no DB extension needed
- Tradeoff: Linear scan over ~9,700 titles; fast enough, but for 100K+ consider an inverted index

### Database
- SQLite for local development (zero-config)
- PostgreSQL-portable: Only standard SQL types used; swap DATABASE_URL env var to migrate

---

## Configuration (Environment Variables)

Copy .env.example to .env and customize:

| Variable | Default | Description |
|----------|---------|-------------|
| DATABASE_URL | sqlite:///./movie_rec.db | DB connection string |
| DATA_DIR | ../data | Directory with MovieLens CSVs |
| HYBRID_ALPHA | 0.5 | Content vs collaborative weight |
| COLLAB_N_NEIGHBORS | 20 | KNN neighbors |
| COLD_START_MIN_RATINGS | 20 | Min ratings for popularity fallback |
| TMDB_API_KEY | (empty) | Optional: TMDb key for posters |

---

## Dataset

MovieLens ml-latest-small by GroupLens Research:
- 9,742 movies, 100,836 ratings from 610 users, 3,683 tags
- Free, no API key required
- License: https://grouplens.org/datasets/movielens/
