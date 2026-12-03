# ApexGrid — Formula 1 Visual Intelligence Platform

> Real Formula 1 telemetry, Kalman-filter tyre strategy modeling, Gemini AI race analysis, and an authenticated fan community.

---

## Links
Frontend - https://apex-grid-x.vercel.app   
Backend - https://apexgridx.onrender.com

---

## Architecture & Key Features

| Layer | Implementation |
|---|---|
| **Live F1 Data** | **Jolpica F1** (`api.jolpi.ca/ergast/f1`) for standings, schedules, results, and pit stops + **OpenF1** (`api.openf1.org/v1`) for real lap telemetry, tyre stints, weather, track outlines, and race control + **FastF1** (`services/fastf1_service.py`) for historical session telemetry |
| **Tyre Strategy** | Kalman-filter state-space degradation model (`services/bayesian_tyre_model.py`) backing `/api/ai/strategy` and OpenF1 stint visualization |
| **GridBot AI** | Authenticated, rate-limited Gemini (`gemini-3.8-flash` with `gemini-3.5-flash-lite` fallback), timeout & error-budget circuit breaker |
| **Auth & Community** | JWT + bcrypt authentication; PostgreSQL/SQLAlchemy-backed posts, upvotes, reactions, comments, team garages, and prediction league |
| **Live Race Rooms** | Authenticated WebSockets with strict room validation, moderation, rate limits, SQL persistence, and Redis Pub/Sub horizontal scaling |
| **Production Stack** | Docker + Compose (PostgreSQL 16, Redis 7, FastAPI, Nginx SPA), `/healthz` & `/readyz`, GitHub Actions CI, Dependabot |

---

## Project Structure

```text
ApexGridX/
├── .github/workflows/ci.yml      # Automated backend + frontend tests, build, and security audits
├── .github/dependabot.yml        # Weekly pip/npm/docker/actions dependency updates
├── backend/
│   ├── main.py                   # FastAPI entrypoint, security headers, CORS, /healthz, /readyz
│   ├── config.py                 # Environment validation & production safeguards
│   ├── database.py               # SQLAlchemy engine & session management
│   ├── models.py                 # ORM models
│   ├── auth.py                   # JWT & bcrypt auth + WebSocket auth
│   ├── cache.py                  # Durable Redis / SQL cache
│   ├── rate_limit.py             # Sliding-window rate limiter & AI daily quotas
│   ├── schemas.py                # Strict Pydantic input validation
│   ├── migrate.py                # Schema creation & initial seed runner
│   ├── ai/                       # Gemini client + GridBot race explainer
│   ├── routers/                  # auth, f1, ai, community, rooms
│   ├── services/                 # Jolpica, OpenF1, FastF1, Bayesian tyre model, F1 context
│   └── tests/                    # Pytest suite
├── database/
│   ├── schema.sql                # PostgreSQL DDL
│   └── migrations/001_initial.sql
├── frontend/
│   ├── public/                   # SEO index.html, favicon.svg, robots.txt, sitemap.xml
│   ├── src/
│   │   ├── api.js                # Environment-aware API & WebSocket client
│   │   ├── App.jsx               # SPA with D-DIN typography, live telemetry, auth, community, 404, legal pages
│   │   └── App.test.js           # Frontend tests
│   ├── Dockerfile
│   └── nginx.conf
└── docker-compose.yml
```

---

## Quick Start

### 1. Docker Compose (Recommended)

```bash
export JWT_SECRET_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')"
export GEMINI_API_KEY="your-gemini-api-key"
docker compose up --build
# Frontend: http://localhost:3000  |  API: http://localhost:8000
```

### 2. Local Development

**Backend:**

```bash
cd backend
pip install -r requirements.txt
cp .env.example .env
python migrate.py
uvicorn main:app --reload --port 8010
```

**Frontend:**

```bash
cd frontend
npm install
cp .env.example .env
npm start
```

### 3. Tests

```bash
# Backend
pytest -v

# Frontend
cd frontend && npm test -- --watchAll=false && npm run build
```

---

## Disclaimer

ApexGrid is an independent, non-commercial educational and fan analytics platform. Formula 1, F1, and related marks belong to their respective owners. Live data is sourced from Jolpica F1, OpenF1, and FastF1; offline demo snapshots are explicitly labeled in both API payloads and UI badges when upstream sources are unreachable.
