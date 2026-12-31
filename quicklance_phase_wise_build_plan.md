# Quicklance — Phase-Wise Build Plan (Antigravity Guide)

**Team:** Team Solenoid  
**Members:** Sri Saswat Das (Backend Lead) & Subham Moharana (Frontend & Research Lead)  
**Goal:** Build and deploy **Quicklance**, a stateless, zero-hallucination web app that turns a single pasted client request (or `.txt`/`.pdf` upload) into a quote-verified, editable project brief, deliverables checklist, and ranked client questions.

---

## 1. Architecture & Non-Negotiable Constraints

* **Frontend:** HTML5, CSS3, Vanilla JavaScript (zero build step, XSS-safe DOM rendering — never use raw `innerHTML` for client text).
* **Backend:** Python 3 + FastAPI + Pydantic (`POST /api/analyze`, `POST /api/reply-loop`).
* **PDF Parsing:** `pypdf` using in-memory `io.BytesIO` (never write uploaded files to disk).
* **Core Engine:** Deterministic Python rules, regex, keyword lists, 4-word negation window, and exact substring **Quote Check Gate** (`quote in raw_text`). **No LLM / AI model in v1.**
* **Storage:** Stateless (no database in v1; requests live only in RAM).
* **Deployment:** Render (FastAPI backend serving static frontend or separate static HTTPS host).
* **Three Tracked Improvements (Round 2: 15 pts | Round 3: 20 pts):**
  1. **Programmatic Quote Check Gate** (`quote in raw_text` required for `Confirmed`)
  2. **Click-to-Highlight Evidence** (clicking any item highlights its `[start, end]` span in the original text)
  3. **Client Reply Loop** (paste client's follow-up reply to update `Unclear`/`Missing` fields with new quotes)

---

## 2. Target Folder Structure

```text
quicklance/
├── backend/
│   ├── main.py              # FastAPI app, CORS, static mount, /api/analyze, /api/reply-loop
│   ├── schemas.py           # Pydantic request/response models
│   ├── ingest.py            # Size guards, .txt & in-memory pypdf BytesIO extraction
│   ├── rules_data.py        # 7 core checklist items + 7 project-type checklists + vague words
│   ├── engine.py            # Tokenizer, type classifier, regex/negation/vague checks, Quote Gate
│   └── brief_builder.py     # Draft brief, deliverables checklist, ranked client questions
├── frontend/
│   ├── index.html           # Split-pane layout (Original Request | Review, Brief, Questions)
│   ├── styles.css           # Clean, accessible styling + highlight & status badges
│   └── app.js               # Fetch calls, XSS-safe Click-to-Highlight, inline editing, Copy buttons
├── tests/
│   ├── samples.json         # 15–20 realistic test requests with expected labels
│   └── test_engine.py       # pytest suite measuring precision (>=95%) & recall (>=85%)
├── requirements.txt         # fastapi, uvicorn, python-multipart, pypdf, pytest
└── README.md                # Architecture, setup, live link, and AI/library disclosures
```

---

## 3. Phase-Wise Build Plan

### Phase 1: Project Setup & API Contract
**Objective:** Initialize the repository, install dependencies, and lock the JSON contract between Backend and Frontend.
- [ ] Initialize Git repo and create the folder structure above.
- [ ] Create `requirements.txt` (`fastapi`, `uvicorn`, `python-multipart`, `pypdf`, `pytest`).
- [ ] Define Pydantic models in `backend/schemas.py`:
  - `ExtractedItem(id, label, status, value, quote, span)`
  - `ClientQuestion(priority, item_id, question, reason)`
  - `AnalyzeResponse(original_text, detected_type, needs_manual_type, items, brief, questions)`
- [ ] Create `backend/main.py` with `GET /api/health` and a stub `POST /api/analyze` returning mock JSON.

> **Antigravity Prompt — Phase 1:**  
> *"Set up the Quicklance FastAPI project using the folder structure in `QUICKLANCE_BUILD_PLAN.md`. Create `requirements.txt`, `backend/schemas.py` with strict Pydantic models, and `backend/main.py` with CORS enabled, a `/api/health` endpoint, and a working stub for `POST /api/analyze`."*

---

### Phase 2: Input Ingestion & Text Normalization
**Objective:** Safely accept pasted text, `.txt`, or `.pdf` files in memory and split sentences while preserving exact character offsets.
- [ ] Implement `backend/ingest.py`:
  - Enforce payload caps: `50 KB` for raw text, `2 MB` for file uploads.
  - For `.pdf`: read into `io.BytesIO`, extract text with `pypdf.PdfReader`.
  - Reject encrypted PDFs (`400 Bad Request`).
  - If extracted PDF text is empty or `< 20` chars, return a friendly error explaining that image-only scanned PDFs are not supported in v1.
- [ ] Add sentence/span tokenizer in `backend/engine.py` that keeps `raw_text` untouched and records `[start, end]` offsets for every match.

> **Antigravity Prompt — Phase 2:**  
> *"Implement `backend/ingest.py` to accept raw text or `.txt`/`.pdf` uploads via FastAPI `Form`/`UploadFile`. Enforce 50 KB text and 2 MB PDF limits, extract PDF text strictly in-memory with `pypdf` and `io.BytesIO`, and return clear 400 errors for encrypted or scanned image-only PDFs."*

---

### Phase 3: Rule Engine, Project-Type Classifier & Negation Checks
**Objective:** Build the deterministic checker covering all 7 core items and 7 project types.
- [ ] Populate `backend/rules_data.py` with:
  - **7 Core Items:** Deliverable, Deadline, Client Input, Definition of Done, Budget/Payment, Constraints, Final Approver.
  - **7 Project Types & Extras:** Website, Mobile App, Python Dev, Audio Transcript, Video/Research, CUDA/GPU, Logo/Design.
  - **Vague-Word List:** `modern`, `simple`, `clean`, `quickly`, `ASAP`, `nice`, `professional`, `user-friendly`, `soon`, `urgent`.
  - **Negation Tokens:** `no`, `not`, `without`, `skip`, `don't`, `dont`, `never`.
- [ ] Implement `detect_project_type(raw_text)` in `backend/engine.py` (returns `detected_type` + `needs_manual_type: True` on ties or zero score; allows optional manual override param).
- [ ] Implement `is_negated(raw_text, match_start)` checking the 4 words immediately preceding a match (e.g., `"no payment needed"` → `Confirmed (Excluded)`).

> **Antigravity Prompt — Phase 3:**  
> *"Create `backend/rules_data.py` with the 7 core checklist rules, 7 project-type checklists, regex patterns for dates/numbers/budgets, vague-word list, and negation tokens. Then implement the type detector and rule matcher in `backend/engine.py` with a 4-word lookbehind negation window."*

---

### Phase 4: Quote Check Gate (Improvement #1) & Brief Builder
**Objective:** Guarantee zero hallucinations and generate the editable brief, checklist, and ranked questions.
- [ ] Add the hard **Quote Check Gate** in `backend/engine.py`:
  - Any `Confirmed` or `Confirmed (Excluded)` item **must** pass `item.quote and item.quote in raw_text` with valid `[start, end]` offsets matching `raw_text[start:end] == item.quote`.
  - If a match only hits a vague word, label it `Unclear` with value `"To be confirmed"`.
  - If no match is found, label it `Missing` with value `"To be confirmed"` and `quote: None`.
- [ ] Implement `backend/brief_builder.py`:
  - Build the draft brief and deliverables checklist using **only** `Confirmed` items; mark all unresolved fields `"To be confirmed"`.
  - Generate and priority-sort client questions (`1 = Scope/Deliverables`, `2 = Deadline`, `3 = Inputs/Content`, `4 = Budget/Approval`, `5 = Vague terms`) with a short `reason` for each.

> **Antigravity Prompt — Phase 4:**  
> *"Add the programmatic Quote Check Gate in `backend/engine.py` so no item can be marked `Confirmed` unless `raw_text[start:end] == quote`. Then build `backend/brief_builder.py` to generate the `To be confirmed` draft brief, deliverables checklist, and priority-ranked client questions with reasons."*

---

### Phase 5: Split-Pane Frontend & Click-to-Highlight (Improvement #2)
**Objective:** Deliver a fast, clean, XSS-safe UI where freelancers can paste, review, highlight, edit, and copy.
- [ ] Build `frontend/index.html` and `frontend/styles.css`:
  - Top input bar: textarea + `.txt`/`.pdf` file picker + 3 clickable demo presets (e.g., Bakery WhatsApp, Fitness Email, Negation/Scope Trap) + **Analyze** button.
  - Split-pane view: **Left pane** shows the original request; **Right pane** shows tabs/sections for **Review**, **Editable Brief & Checklist**, and **Ranked Questions**.
- [ ] Build `frontend/app.js`:
  - **XSS-Safe Rendering:** Render `original_text` strictly with `document.createTextNode()`.
  - **Click-to-Highlight:** Clicking any `Confirmed` or `Unclear` card slices `original_text` by `[start, end]`, wraps the quote in `<mark>`, and scrolls it into view.
  - **Inline Editing & Copy:** Allow editing any field/status/question and provide one-click **Copy Brief** and **Copy Questions** buttons.

> **Antigravity Prompt — Phase 5:**  
> *"Build `frontend/index.html`, `frontend/styles.css`, and `frontend/app.js` connecting to `POST /api/analyze`. Include 3 demo presets, a split-pane layout, XSS-safe DOM rendering using `createTextNode`, Click-to-Highlight using `[start, end]` spans, inline editing for all brief fields, and one-click Copy buttons."*

---

### Phase 6: Accuracy Benchmark (`pytest`) & Round 2 Deployment
**Objective:** Prove reliability with automated tests and deploy a judge-accessible HTTPS link.
- [ ] Create `tests/samples.json` with 15–20 diverse client requests (vague WhatsApp chats, detailed emails, negation traps, multi-domain requests).
- [ ] Write `tests/test_engine.py` using `pytest` to verify:
  - Quote Check Gate never fails (`quote in raw_text` for 100% of Confirmed items).
  - Precision target: **≥ 95%** of Confirmed items truly stated.
  - Recall target: **≥ 85%** of stated requirements detected.
  - Edge cases: empty input, oversized payload, scanned PDF error, negation handling.
- [ ] Mount `frontend/` via FastAPI `StaticFiles` (single URL) and deploy to **Render**.
- [ ] Test the live HTTPS link in an Incognito window.

> **Antigravity Prompt — Phase 6:**  
> *"Create `tests/samples.json` with 15 realistic freelance project requests and `tests/test_engine.py` to test quote verification, negation handling, scanned-PDF errors, and precision/recall metrics via `pytest`. Mount `frontend/` in `backend/main.py` so the app deploys cleanly as a single service on Render."*

---

### Phase 7: Round 3 — Client Reply Loop (Improvement #3) & Final Polish
**Objective:** Deliver the third tracked improvement and incorporate real freelancer feedback.
- [ ] Add `POST /api/reply-loop` in `backend/main.py`:
  - Accepts current `items[]` + `reply_text`.
  - Runs the rule engine + Quote Check Gate **only** on items currently marked `Unclear` or `Missing`.
  - Flips answered items to `Confirmed` with the new verbatim quote from `reply_text`.
- [ ] Add a **Paste Client Reply** panel in `frontend/` that calls `/api/reply-loop` and updates the brief live.
- [ ] Run usability tests with 5–10 freelancers, log edge-case phrasing fixes, and update `README.md` with test results and transparent AI/library disclosures.