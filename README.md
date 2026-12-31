# Quicklance

**Team Solenoid** — Sri Saswat Das (Backend Lead) & Subham Moharana (Frontend & Research Lead)

Quicklance is a stateless, zero-hallucination web application that converts a single pasted client request (or `.txt` / `.pdf` upload) into a quote-verified, editable project brief, deliverables checklist, and priority-ranked client questions.

## Architecture

- **Frontend:** HTML5, CSS3, Vanilla JavaScript (`frontend/`) — zero build step, XSS-safe DOM rendering (`document.createTextNode`), Click-to-Highlight evidence spans, inline editing, and Client Reply Loop.
- **Backend:** Python 3, FastAPI, Pydantic (`backend/`) — `GET /api/health`, `POST /api/analyze`, `POST /api/reply-loop`, and static frontend mount at `/`.
- **PDF Ingestion:** In-memory `pypdf` via `io.BytesIO` (never writes uploaded files to disk). Enforces 50 KB raw text and 2 MB file upload caps, rejecting encrypted and image-only scanned PDFs.
- **Deterministic Core Engine:** Regex rules, keyword project-type classifier (7 project types), 4-word negation lookbehind (`Confirmed (Excluded)`), vague-word detection (`Unclear`), and the **Quote Check Gate** (`raw_text[start:end] == quote`).

## Local Setup

```bash
pip install -r requirements.txt
python main.py
```

Or with `uvicorn` directly:

```bash
uvicorn backend.main:app --reload --port 1863
```

Open `http://127.0.0.1:1863` in your browser. Both backend (`backend/*.py`) and frontend (`frontend/*.html`, `*.css`, `*.js`) changes automatically reload the server and refresh the browser.

## Documentation

All project documentation is located in the [`documentation/`](documentation/README.md) folder.

## Running Tests

```bash
python -m pytest -v
```

## AI & Library Disclosures

- **No LLM / AI model in v1:** All extraction, classification, negation detection, and brief/question generation are 100% deterministic Python rules.
- **Libraries:** `fastapi`, `uvicorn`, `python-multipart`, `pypdf`, `pytest`.
