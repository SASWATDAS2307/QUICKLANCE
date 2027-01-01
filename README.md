# Quicklance

**Team Solenoid** — Sri Saswat Das (Backend Lead) & Subham Moharana (Frontend & Research Lead)

Quicklance is a stateless, zero-hallucination web application that converts a single pasted client request (or `.txt` / `.pdf` upload) into a quote-verified, editable project brief, deliverables checklist, priority-ranked client questions, and a copy-ready client reply.

## Architecture

- **Multi-Page Glassmorphic Frontend (`frontend/`):**
  - `index.html` — Product overview, 3 verification summary cards, and 7 project category cards (`Website`, `Mobile App`, `Python Dev`, `Audio Transcript`, `Video/Research`, `CUDA/GPU`, `Logo/Design`).
  - `analyzer.html` — Unscrollable single-screen split-pane workspace with **Original Request** on the left and **Review**, **Editable Brief & Checklist**, **Ranked Questions**, and **Questions** (AI-drafted copyable reply) on the right, plus a 3-stage Upload → Scan → Analyze loader and drag-and-drop PDF/TXT upload.
  - `documentation.html` — Dedicated plain-text documentation page.
  - Includes a **Moon / Sun** theme toggle with a circular wipe-out transition between Orange/White/Yellow Glassmorphism and Black/White/Grey Monochrome Dark Mode, plus brand logo copy/drag protection.
- **Backend (`backend/`):** Python 3, FastAPI, Pydantic (`GET /api/health`, `GET /api/dev/version`, `POST /api/analyze`, `POST /api/reply-loop`), in-memory TTL response cache, and per-IP rate limiting.
- **PDF Ingestion (`backend/ingest.py`):** In-memory `pypdf` via `io.BytesIO` (never writes uploaded files to disk). Enforces 50 KB raw text and 10 MB file upload caps, rejecting password-protected and image-only scanned PDFs.
- **Rule Engine + Gated Groq LLM (`backend/engine.py`, `backend/ai_fallback.py`):** Deterministic regex rules, 7 project-type classifiers, 4-word negation lookbehind (`Confirmed (Excluded)`), vague-word detection (`Unclear`), and the **Quote Check Gate** (`raw_text[start:end] == quote`). When `GROQ_API_KEY` is configured in `.env`, Groq assists on unresolved gaps (still enforced by the Quote Check Gate) and drafts the copy-ready reply in the **Questions** tab.
- **Vercel Deployment (`api/index.py`, `vercel.json`):** Configured for `@vercel/python` (`/api/*`) and `@vercel/static` (`frontend/*`), with `.env` ignored in `.gitignore` and `.vercelignore`.

## Local Setup

```bash
pip install -r requirements.txt
python main.py
```

Open `http://127.0.0.1:1863` in your browser. Both backend (`backend/*.py`) and frontend (`frontend/*.html`, `*.css`, `*.js`) changes automatically reload the server and refresh the browser.

## Running Tests

```bash
python -m pytest -v
```

## Documentation

All project documentation is located in the [`documentation/`](documentation/README.md) folder and at `/documentation.html` in the web app.
