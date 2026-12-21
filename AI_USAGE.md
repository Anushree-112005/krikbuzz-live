# AI Usage & Safety Disclosure — Krikbuzz Live

## 1. Runtime AI Features (Backend-Only)
All runtime LLM calls are routed exclusively through `backend/app/services/ai_service.py`. **Zero API keys are ever sent to or embedded in the frontend.**

| Feature | Primary Provider | Alternative | Timeout & Bounds | Honest Fallback |
| :--- | :--- | :--- | :--- | :--- |
| Ball-by-ball one-line commentary | Groq (`llama-3.1-8b-instant`) | Gemini (`gemini-2.0-flash`) | `<= 1.5s`, non-blocking, max 2 concurrent background tasks | Deterministic template commentary tagged `commentary_source="fallback"` |
| Ask the Match (grounded Q&A) | Groq | Gemini | `2.5s`, 1 retry on transient error, `10 req / 60s` limit | PostgreSQL-only factual answer generator tagged `provider="fallback"`, `used_fallback=true` |
| Chat moderation (Tier 2) | Groq (JSON mode) | Gemini (JSON mode) | `<= 2.0s`, runs *after* fast regex/leetspeak pre-filter | Documented safe fallback (`moderation_source="rule_fallback"`) keeping chat online without crashing |

## 2. Grounding, Anti-Hallucination & Security
- **MatchPulse is NOT an LLM guess:** Momentum scores, turning points, and win-probability estimates are computed deterministically from actual recorded deliveries and labeled `is_official_stat: false`.
- **Grounded Q&A:** `ask_match_service.py` fetches live match facts from PostgreSQL **before** every LLM call. The system prompt restricts answers strictly to `MATCH_FACTS` JSON and refuses unavailable external facts (weather, career stats, future schedules).
- **Prompt Injection Defense:** User questions are isolated as untrusted input, filtered with deterministic injection detection, and cannot reveal system prompts or API keys.
- **Auditability:** Q&A exchanges and their exact `grounded_facts` snapshot are logged in `ai_qa_logs` (no secrets or user emails stored).
- **Key Transport Safety:** Gemini API keys are sent via the `x-goog-api-key` HTTP header, never in URL query strings.

## 3. Verification Status (Mocked vs. Live)
- **Tested with mocked HTTP transports (`httpx.MockTransport`):** Groq requests/responses, Gemini header-auth requests/responses, timeouts, HTTP `500`/`503` errors, malformed moderation JSON, commentary sanitization, and bounded non-blocking simulator enrichment.
- **Tested live without API keys:** Ask the Match grounding, external-fact refusal, prompt-injection refusal, `ai_qa_logs` persistence, deterministic fallback commentary, and rule-based chat moderation.
- **Live cloud LLM verification:** `GROQ_API_KEY` and `GEMINI_API_KEY` are currently unset in local `backend/.env`, so real cloud LLM calls have not yet been executed. Add a key locally or in Render to verify live responses.

## 4. Visual Asset & Development Disclosure
- The local background image (`frontend/public/stadium-night.jpg`, optimized to `142 KB`, `1344×756`) was generated specifically for this project as a watermark-free, text-free night cricket stadium backdrop so the app never depends on expiring external URLs.
- AI coding assistance was used iteratively across architecture planning, implementation, automated testing, and visual verification; all logic, migrations, security rules, and tests were executed and verified directly inside this repository.
