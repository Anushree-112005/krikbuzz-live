# Krikbuzz Live — The MatchPulse Experience

**Beyond the Score. Inside the Game.**

An AI-powered, real-time cricket match centre built for **India AI Open Round 2**. Beyond a conventional scoreboard, **Krikbuzz Live** delivers **MatchPulse** (a live momentum tracker computed from actual deliveries), **BallVision** (animated delivery feed with honest AI/fallback commentary badges), **PredictX Arena** (next-over predictions + leaderboard), **Stadium Social** (rate-limited, moderated live fan chat), and **Ask the Match** (grounded match Q&A).

> [!NOTE]
> **MatchPulse** momentum scores and win probabilities are **unofficial Krikbuzz Live analytics indices** computed solely from recorded deliveries and match state. They are clearly labeled as unofficial throughout the API and UI.

---

## Tech Stack
- **Frontend:** React 18, Vite, TypeScript, Tailwind CSS v4, Framer Motion, Recharts, Lucide React, React Router, Axios
- **Backend:** Python 3.11.9, FastAPI, SQLAlchemy 2.x (async), `asyncpg`, Alembic, PyJWT, bcrypt, `httpx`
- **Database:** PostgreSQL (local PostgreSQL 18 for development; Render Managed PostgreSQL / Neon for production)
- **Real-Time:** Native WebSockets (`/ws?matchId=:id&since=:seq`) with durable replay & sequence deduplication
- **AI:** Groq (primary, low latency) or Gemini (configurable) via secure backend integration with deterministic fallbacks
- **Deployment Configs:** Vercel (`frontend/vercel.json`) + Render (`render.yaml`, `backend/runtime.txt`)

---

## Key Features
1. **Authentication & RBAC:** Signup/login with bcrypt-hashed passwords, HS256 JWTs, `fan` and `admin` roles (`require_admin` / `require_fan`).
2. **Accurate Cricket Scoring Engine:** Handles normal runs, boundaries, wides, no-balls, byes, leg-byes, strike rotation, non-striker run-outs, maiden overs, CRR/RRR, innings breaks, chases, defenders, and ties.
3. **Always-Live Demo Simulator (`match_id = "demo"`):** Starts once via FastAPI `lifespan`, persists deliveries every `2.8s` (< `3s`), transitions through innings breaks and match completion, and restarts cycles cleanly without resetting global `latest_seq`.
4. **Native WebSocket Replay:** Monotonic `seq` numbers persisted in PostgreSQL (`match_events`) before broadcast; reconnecting clients pass `since=<seq>` to replay missed events without gaps or duplicates.
5. **MatchPulse Analytics:** Momentum curve (`-100..+100`), explainable turning points, phase-aware deltas, over buckets (`0-5`, `6-10`, `11+`), and win-probability estimate.
6. **PredictX Arena & Leaderboard:** Over predictions (`0-5`, `6-10`, `11+`), lock enforcement once an over starts (even on an opening wide), idempotent scoring (`+10` exact, `+3` adjacent, `0` miss), and live leaderboard ranked by points, accuracy, and streak.
7. **Stadium Social Chat:** 5 messages / 10 seconds sliding-window rate limit (`429` + `Retry-After`), two-tier moderation (rule pre-filter + AI JSON check; `422` rejects without persisting/broadcasting), and live WS broadcast.
8. **Ask the Match AI:** Strictly grounded in stored PostgreSQL records, prompt-injection resistant, audited in `ai_qa_logs`, with clear fallback tagging when AI credentials are absent or unavailable.
9. **Premium Night-Stadium UI:** Photorealistic local stadium background (`frontend/public/stadium-night.jpg`, optimized to `142 KB`), translucent layered panels, responsive desktop/tablet/mobile layouts, and an admin-only simulation console.

---

## Exact API Contract

| Method | Path | Auth | Notes |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/health` | Public | Returns `{"status":"ok"}` |
| `POST` | `/api/auth/signup` | Public | Body: `{"email","password","name"}` → assigns `fan` role, returns `201 {"token","user"}` |
| `POST` | `/api/auth/login` | Public | Body: `{"email","password"}` → returns `{"token","user"}` |
| `GET` | `/api/auth/me` | Bearer | Returns authenticated user profile |
| `GET` | `/api/matches` | Public | Lists matches with live score summaries |
| `GET` | `/api/matches/{id}/balls?since={seq}` | Public | Returns `{"balls":[...]}` with `type:"ball"` and `seq > since` |
| `GET` | `/api/matches/{id}/analytics` | Public | Scorecard + MatchPulse series, turning points & disclaimer |
| `POST` | `/api/matches/{id}/predictions` | Fan | Body: `{"innings":1,"over":1,"bucket":"0-5\|6-10\|11+"}` |
| `GET` | `/api/matches/{id}/predictions/me` | Bearer | Returns caller's predictions for the match |
| `GET` | `/api/matches/{id}/leaderboard` | Public | Ranked by points, accuracy, streak |
| `GET` | `/api/matches/{id}/chat` | Public | Chronological approved chat history |
| `POST` | `/api/matches/{id}/chat` | Bearer | Body: `{"text":"..."}` (`429` rate limit, `422` blocked abuse) |
| `POST` | `/api/matches/{id}/ask` | Optional | Body: `{"question":"..."}` → `{"answer","grounded_facts","provider","used_fallback"}` |
| `POST` | `/api/matches/{id}/simulate` | Admin | Triggers delivery simulation or manual override |
| `WS` | `/ws?matchId={id}&since={seq}` | Public | Streams `ball`, `chat`, `commentary_update`, `prediction_scored`, `match_status`, `match_reset` |

---

## Local Development Setup

### Prerequisites
- Python `3.11+`
- Node.js `20+` and npm
- PostgreSQL running locally on `localhost:5432` with an empty `krikbuzz_live` database

### 1. Backend
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements.txt
Copy-Item .env.example .env
# Edit backend/.env locally: set DATABASE_URL password and JWT_SECRET_KEY (and optional GROQ_API_KEY / ADMIN_*)
.\.venv\Scripts\python.exe -m app.core.db_check
.\.venv\Scripts\alembic.exe upgrade head
.\.venv\Scripts\python.exe -m app.seeds.demo_match
.\.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000
```

### 2. Frontend
```powershell
cd frontend
npm install
Copy-Item .env.example .env   # optional for local defaults
npm run dev
```
Open `http://127.0.0.1:5173`.

---

## Running Tests & Builds
```powershell
# Backend (37 tests against PostgreSQL 18)
cd backend
.\.venv\Scripts\pytest.exe -v

# Frontend (typecheck, Vitest, production build)
cd frontend
npm run typecheck
npm run test
npm run build
```

---

## Known Limitations
- **Single-worker state:** The WebSocket room manager, sliding-window rate limiter, and simulator lock are in-process and require `--workers 1` (configured in `render.yaml`). Horizontal multi-worker scaling requires Redis pub/sub and distributed locking.
- **Live LLM verification pending:** Groq and Gemini integrations are fully implemented and verified via mocked HTTP transports plus live fallback mode; add a real `GROQ_API_KEY` (or `GEMINI_API_KEY`) to verify live provider responses.
- **Render Free tier sleep:** Render Free web services spin down on idle, pausing the background demo simulator until traffic resumes. Render Starter keeps it always live.
- **Unofficial win probability:** First-innings win probability uses a format par-rate baseline rather than historical ML models.
- **No dedicated simulator pause/status endpoint:** Admin Console triggers `POST /api/matches/:id/simulate` and displays live match status and `latest_seq` from `GET /api/matches`.

---

## Additional Documentation
- [ARCHITECTURE.md](ARCHITECTURE.md) — system design, database schema, WebSocket replay, scoring & AI pipelines
- [DEPLOYMENT.md](DEPLOYMENT.md) — Managed PostgreSQL, Render, Vercel, Alembic, and environment variable checklist
- [AI_USAGE.md](AI_USAGE.md) — transparent AI provider, fallback, grounding, and tooling disclosure
