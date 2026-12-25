# Deployment Guide — Krikbuzz Live

> [!IMPORTANT]
> Never connect production to your local PostgreSQL 18 instance and never commit `.env` files, API keys, or passwords to GitHub.

## Recommended Stack
- **Database:** **Render Managed PostgreSQL** (primary recommendation alongside Render Web Service) — *alternative:* **Neon Serverless Postgres**.
- **Backend:** **Render Web Service** (Python `3.11.9`, single worker `--workers 1`).
- **Frontend:** **Vercel** (root directory: `frontend/`).

---

## 1. Deploy Database & Backend on Render

A ready-to-use Blueprint is provided in [render.yaml](render.yaml).

1. Push your reviewed repository to GitHub (`main` branch).
2. In the **Render Dashboard**, choose **New → Blueprint** and select your `krikbuzz-live` repository.
3. Render provisions:
   - **`krikbuzz-live-db`** (Managed PostgreSQL) — connection string injected automatically into `DATABASE_URL` (auto-normalized to `postgresql+asyncpg://`).
   - **`krikbuzz-live-api`** (Web Service, **Free** tier):
     - Root directory: `backend`
     - Build: `pip install -r requirements.txt`
     - Start: `alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT --workers 1` *(runs migrations idempotently on startup because Render Free does not support `preDeployCommand`)*
     - Health check: `/api/health`
     - `JWT_SECRET_KEY` auto-generated securely (`generateValue: true`)
4. **Configure required secrets manually in Render Dashboard (`Environment`):**

| Variable | Required | Value |
| :--- | :--- | :--- |
| `CORS_ORIGINS` | **Yes** | Exact Vercel URL, e.g. `https://krikbuzz-live.vercel.app` (no `*`) |
| `ADMIN_EMAIL` | Recommended | Email for auto-seeded admin account |
| `ADMIN_PASSWORD` | Recommended | Strong unique password for admin account |
| `GROQ_API_KEY` | Optional (AI) | Groq API key (primary low-latency AI provider) |
| `GEMINI_API_KEY` | Optional (AI) | Gemini API key (only needed if `AI_PROVIDER=gemini`) |

> [!TIP]
> **Free vs Starter plan:** Render Free web services spin down on idle, pausing the in-process always-live demo simulator until the next request. Use **Render Starter** (configured in `render.yaml`) to keep the simulator running 24/7.

---

## 2. Deploy Frontend on Vercel

1. In the **Vercel Dashboard**, click **Add New → Project** and import `krikbuzz-live`.
2. Set **Root Directory** to `frontend`.
3. Confirm build settings:
   - Framework Preset: `Vite`
   - Build Command: `npm run build`
   - Output Directory: `dist`
4. **Configure Environment Variables in Vercel:**

| Variable | Value |
| :--- | :--- |
| `VITE_API_BASE_URL` | `https://<your-render-service>.onrender.com` |
| `VITE_WS_BASE_URL` | `wss://<your-render-service>.onrender.com` |
| `VITE_DEFAULT_MATCH_ID` | `demo` |

5. Deploy. [frontend/vercel.json](frontend/vercel.json) automatically handles SPA route rewrites (`/login`, `/register`, `/admin`, `/matches/:id`), immutable caching for `/stadium-night.jpg`, and security headers.
6. Copy your final Vercel production URL back into Render's `CORS_ORIGINS` environment variable and redeploy Render if needed.

---

## 3. Manual Alembic Migration Reference (if using an external DB like Neon)

```powershell
cd backend
$env:DATABASE_URL="postgresql://USER:PASSWORD@HOST:5432/DBNAME?sslmode=require"
.\.venv\Scripts\alembic.exe upgrade head
.\.venv\Scripts\python.exe -m app.seeds.demo_match
```

*(Note: for `asyncpg` SSL with managed providers outside Render internal networking, append `?ssl=require` rather than `sslmode=require` if using the `postgresql+asyncpg://` URL directly.)*

---

## 4. Post-Deployment Smoke Verification Checklist
1. `GET https://<backend>/api/health` → `{"status":"ok"}`.
2. `GET https://<backend>/docs` → `404` (verifies production docs lockdown).
3. `GET https://<backend>/api/matches` → includes `id: "demo"` with `status: "live"`.
4. Wait 4 seconds and call `GET https://<backend>/api/matches` again → `latest_seq` increased (proves continuous simulator persistence).
5. Open `https://<frontend>/` on desktop and mobile:
   - Stadium background photograph loads cleanly (`/stadium-night.jpg` returns `200`).
   - Top-right badge transitions to green `LIVE #<seq>` over `wss://`.
   - Hard-refresh `/login`, `/register`, and `/admin` → no `404` errors.
6. Sign up as a fan, lock a prediction, send a chat message, test Ask the Match, and verify unauthorized `POST /api/matches/demo/simulate` returns `403`.
