# Quicklance Documentation

All markdown documentation for **Quicklance** is organized in this folder.

## Contents

- [Phase-Wise Build Plan](quicklance_phase_wise_build_plan.md) — Full architectural constraints, folder structure, and 7-phase implementation plan.

## Server & Auto-Change System

- **Port:** `1863` (configurable via the `PORT` environment variable, defaulting to `1863`).
- **Auto-Reload (Backend & Frontend):** Running `python main.py` (or `uvicorn backend.main:app --reload --port 1863 --reload-dirs backend --reload-dirs frontend`) watches both `backend/` (`*.py`) and `frontend/` (`*.html`, `*.css`, `*.js`).
  - The backend exposes `GET /api/dev/version`, which computes a file modification signature across `backend/` and `frontend/`.
  - The frontend polls `/api/dev/version` in local development and automatically refreshes the browser whenever backend or frontend files change.

## Hybrid AI Fallback & Scalability

- **Zero-Hallucination Hybrid AI (`backend/ai_fallback.py`):**
  - Disabled by default (`QUICKLANCE_AI_ENABLED=0`), keeping v1 100% deterministic.
  - When `QUICKLANCE_AI_ENABLED=1` and `GEMINI_API_KEY` or `OPENAI_API_KEY` is set, AI is invoked **only** for `Unclear` / `Missing` items after the deterministic regex pass.
  - Every AI-extracted item is strictly validated by the programmatic **Quote Check Gate** (`raw_text[start:end] == quote`); any non-verbatim quote is rejected.
- **Caching & Rate Limiting (`backend/main.py`):**
  - In-memory TTL response cache (`QUICKLANCE_CACHE_TTL`, `QUICKLANCE_CACHE_MAX`) keyed by SHA-256 of `(raw_text, manual_type, ai_enabled)`.
  - Per-IP sliding-window rate limiter (`QUICKLANCE_RATE_LIMIT`, default `120` req/min).
- **Production Container (`Dockerfile`):**
  - Runs `uvicorn backend.main:app` with 4 workers on port `1863` (`--reload` disabled in production).

## API Endpoints

- `GET /api/health` — Health check (`status`, `ai_enabled`, `cache_entries`).
- `GET /api/dev/version` — File watch signature for local auto-reload.
- `POST /api/analyze` — Accepts pasted text or `.txt`/`.pdf` upload (`Form`/`UploadFile`) and returns quote-verified items, editable brief, and ranked questions.
- `POST /api/reply-loop` — Accepts existing items and a client's follow-up reply to resolve `Unclear`/`Missing` items with new verbatim quotes.
- `GET /` — Serves the static frontend from `frontend/`.
