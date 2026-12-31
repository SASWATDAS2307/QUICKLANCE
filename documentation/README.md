# Quicklance Documentation

All markdown documentation for **Quicklance** is organized in this folder.

## Contents

- [Phase-Wise Build Plan](quicklance_phase_wise_build_plan.md) — Full architectural constraints, folder structure, and 7-phase implementation plan.

## Server & Auto-Change System

- **Port:** `1863` (configurable via the `PORT` environment variable, defaulting to `1863`).
- **Auto-Reload (Backend & Frontend):** Running `python main.py` (or `uvicorn backend.main:app --reload --port 1863 --reload-dirs backend --reload-dirs frontend`) watches both `backend/` (`*.py`) and `frontend/` (`*.html`, `*.css`, `*.js`).
  - The backend exposes `GET /api/dev/version`, which computes a file modification signature across `backend/` and `frontend/`.
  - The frontend polls `/api/dev/version` in local development and automatically refreshes the browser whenever backend or frontend files change.

## API Endpoints

- `GET /api/health` — Health check (`{"status": "ok"}`).
- `GET /api/dev/version` — File watch signature for local auto-reload.
- `POST /api/analyze` — Accepts pasted text or `.txt`/`.pdf` upload (`Form`/`UploadFile`) and returns quote-verified items, editable brief, and ranked questions.
- `POST /api/reply-loop` — Accepts existing items and a client's follow-up reply to resolve `Unclear`/`Missing` items with new verbatim quotes.
- `GET /` — Serves the static frontend from `frontend/`.
