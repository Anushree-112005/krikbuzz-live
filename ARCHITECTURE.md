# Architecture — Krikbuzz Live

## 1. System Overview

```mermaid
flowchart TB
    Browser["React + Vite + TS Frontend (Vercel)"] -->|"HTTPS REST"| API["FastAPI Backend (Render, 1 worker)"]
    Browser -->|"WSS /ws?matchId=demo&since=seq"| WS["MatchWebSocketManager"]
    API --> Scoring["Scoring Engine + MatchPulse"]
    API --> PredictX["PredictX & Leaderboard Service"]
    API --> Social["Chat Rate Limiter + 2-Tier Moderation"]
    API --> AskAI["Ask the Match Grounded QA"]
    SIM["DemoMatchSimulator (asyncio task, <=3s)"] --> Scoring
    SIM --> PredictX
    SIM -.->|"Non-blocking, bounded"| AI["UnifiedAIService (Groq / Gemini)"]
    Social --> AI
    AskAI --> AI
    Scoring --> DB[("PostgreSQL (asyncpg + SQLAlchemy 2.x + Alembic)")]
    PredictX --> DB
    Social --> DB
    AskAI --> DB
    DB -->|"Commit before broadcast"| WS
    WS --> Browser
```

## 2. Backend Layers (`backend/app/`)
- **`core/`**: Environment-based `Settings` with fail-fast production checks (`validate_production_settings`), async SQLAlchemy engine/session factory, `bcrypt` + `PyJWT` (`HS256`) helpers, and `SlidingWindowRateLimiter`.
- **`models/`**: 10 PostgreSQL tables managed by Alembic (`0001_initial_schema.py`):
  - `users`, `matches` (string PK so `"demo"` is first-class; monotonic `latest_seq`), `players`, `innings`, `deliveries`, `match_events` (durable WS replay log indexed on `(match_id, seq)`), `predictions` (unique per `match_id, user_id, innings, over`), `user_scores`, `chat_messages`, `ai_qa_logs`.
- **`services/`**:
  - `scoring_engine.py` — pure, zero-I/O cricket rules engine recomputing authoritative state from ordered deliveries (extras, strike rotation, non-striker run-out, maidens, CRR/RRR, completion states).
  - `matchpulse.py` — deterministic, explainable momentum (`-100..+100`) with exponential decay (`0.88`), phase multipliers (powerplay/middle/death), turning-point detection (`|delta| >= 12.0` or wicket), and unofficial win-probability estimate.
  - `scoring_service.py` — row-locked (`SELECT ... FOR UPDATE`) PostgreSQL persistence writing `deliveries` and `match_events` in one atomic transaction.
  - `ws_manager.py` — registers connecting clients with `is_replaying=True` **before** querying `match_events`, buffers concurrent broadcasts in `pending_queue`, drains with strict `seq > last_sent_seq` deduplication, and flips to direct broadcast cleanly.
  - `simulator.py` — singleton-guarded `asyncio` loop running every `2.8s` via FastAPI `lifespan`; automatically cycles `live → innings_break → 2nd innings → completed → match_reset` while keeping `matches.latest_seq` strictly increasing forever.
  - `predictions_service.py` — lock check includes illegal balls (opening wide locks the over), idempotent `FOR UPDATE` scoring (`+10` exact, `+3` adjacent, `0` miss), leaderboard ranking (`total_points`, `accuracy`, `current_streak`).
  - `chat_moderation.py` + `ai_service.py` — two-tier moderation (rule/leetspeak pre-filter → structured JSON AI check → documented `rule_fallback`), non-blocking bounded commentary enrichment (`max_commentary_tasks=2`), and strictly grounded `ask_match_service.py`.

## 3. Frontend Architecture (`frontend/src/`)
- **Typed API Client (`lib/apiClient.ts`):** Axios instance attaching JWT bearer token automatically and normalizing FastAPI `422` and `429 Retry-After` errors.
- **Real-Time Sync (`hooks/useMatchSocket.ts` + `lib/matchSync.ts`):** Connects to `/ws?matchId=:id&since=:seq`, tracks highest `seq`, suppresses duplicate events, sends 20s heartbeats, marks stale connections after 45s silence, and reconnects with exponential backoff + jitter.
- **Visual Design:** Fixed optimized local stadium image (`public/stadium-night.jpg`, `142 KB`) layered beneath translucent navy/emerald glass panels with distinct identities for MatchPulse, BallVision, PredictX Arena, Stadium Social, and Ask the Match.
- **Bundle Splitting (`vite.config.ts`):** Splits `vendor-react`, `vendor-charts` (`recharts`), and `vendor-motion` (`framer-motion`) into cacheable chunks.

## 4. Security Controls
- **No hardcoded credentials:** All secrets loaded from environment variables; `backend/.env` and `frontend/.env` are gitignored.
- **Production fail-fast validation:** When `APP_ENV=production`, startup aborts if `JWT_SECRET_KEY` is missing/placeholder/`< 32` chars, if `DATABASE_URL` is missing/placeholder/localhost, or if `CORS_ORIGINS` is empty or `"*"`.
- **Disabled API docs in production:** `/docs`, `/redoc`, and `/openapi.json` return `404` when `APP_ENV=production`.
- **RBAC & Anti-Impersonation:** Public signup always assigns `fan`. Predictions enforce `require_fan`; simulation enforces `require_admin`. Chat & predictions derive `user_id` strictly from JWT, ignoring client-supplied IDs.
- **Prompt Injection Defense:** Ask the Match isolates `USER_QUESTION` as untrusted data, rejects injection keywords deterministically, and never passes API keys inside URLs (Gemini uses `x-goog-api-key` header).
