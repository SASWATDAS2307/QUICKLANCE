import hashlib
import os
import time
from collections import defaultdict, deque
from pathlib import Path
from threading import Lock
from typing import Deque, Dict, Optional, Tuple
from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from backend.ai_fallback import generate_client_reply_with_ai, is_ai_enabled
from backend.brief_builder import build_brief_and_questions
from backend.engine import analyze_text, merge_reply_into_items
from backend.ingest import MAX_TEXT_BYTES, extract_input_text
from backend.schemas import AnalyzeResponse, ReplyLoopRequest, ReplyLoopResponse

app = FastAPI(title="Quicklance API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


BASE_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = BASE_DIR / "backend"
FRONTEND_DIR = BASE_DIR / "frontend"


def _load_dotenv() -> None:
    """Load key=value pairs from .env if present (without overriding existing env vars)."""
    env_path = BASE_DIR / ".env"
    if not env_path.exists():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip().strip('"').strip("'")
        if key and val and key not in os.environ:
            os.environ[key] = val


_load_dotenv()
DEFAULT_PORT = int(os.getenv("PORT", "1863"))

# Lightweight in-memory TTL cache & per-IP rate limiter for scalability
CACHE_TTL_SECONDS = int(os.getenv("QUICKLANCE_CACHE_TTL", "600"))
CACHE_MAX_ENTRIES = int(os.getenv("QUICKLANCE_CACHE_MAX", "256"))
RATE_LIMIT_PER_MIN = int(os.getenv("QUICKLANCE_RATE_LIMIT", "120"))

_analyze_cache: Dict[str, Tuple[float, AnalyzeResponse]] = {}
_rate_buckets: Dict[str, Deque[float]] = defaultdict(deque)
_state_lock = Lock()


def _enforce_rate_limit(client_ip: str) -> None:
    if RATE_LIMIT_PER_MIN <= 0:
        return
    now = time.monotonic()
    with _state_lock:
        bucket = _rate_buckets[client_ip]
        while bucket and now - bucket[0] > 60.0:
            bucket.popleft()
        if len(bucket) >= RATE_LIMIT_PER_MIN:
            raise HTTPException(status_code=429, detail="Rate limit exceeded. Please wait a minute.")
        bucket.append(now)


def _cache_key(raw_text: str, manual_type: Optional[str]) -> str:
    payload = f"{raw_text}|{manual_type or ''}|{int(is_ai_enabled())}".encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def _get_watch_signature() -> str:
    """Return a lightweight signature of backend and frontend file mtimes for auto-reload."""
    mtimes: list[str] = []
    for folder, patterns in (
        (BACKEND_DIR, ("*.py",)),
        (FRONTEND_DIR, ("*.html", "*.css", "*.js")),
    ):
        if not folder.exists():
            continue
        for pattern in patterns:
            for file_path in sorted(folder.rglob(pattern)):
                try:
                    mtimes.append(f"{file_path.name}:{file_path.stat().st_mtime_ns}")
                except OSError:
                    continue
    return str(hash("|".join(mtimes)))


@app.get("/api/health")
def health_check():
    with _state_lock:
        cache_size = len(_analyze_cache)
    return {
        "status": "ok",
        "ai_enabled": is_ai_enabled(),
        "cache_entries": cache_size,
    }


@app.get("/api/dev/version")
def dev_version():
    return {"version": _get_watch_signature()}


@app.post("/api/analyze", response_model=AnalyzeResponse)
async def analyze_request(
    request: Request,
    text: Optional[str] = Form(default=None),
    file: Optional[UploadFile] = File(default=None),
    manual_type: Optional[str] = Form(default=None),
):
    client_ip = request.client.host if request.client else "unknown"
    _enforce_rate_limit(client_ip)

    raw_text = await extract_input_text(text=text, file=file)
    key = _cache_key(raw_text, manual_type)
    now = time.monotonic()

    with _state_lock:
        cached = _analyze_cache.get(key)
        if cached and now - cached[0] < CACHE_TTL_SECONDS:
            return cached[1]

    detected_type, needs_manual, items = analyze_text(raw_text, manual_type=manual_type)
    brief, questions = build_brief_and_questions(detected_type, items, raw_text=raw_text)
    ai_reply_draft = generate_client_reply_with_ai(raw_text, detected_type, items, questions)

    response = AnalyzeResponse(
        original_text=raw_text,
        detected_type=detected_type,
        needs_manual_type=needs_manual,
        items=items,
        brief=brief,
        questions=questions,
        ai_reply_draft=ai_reply_draft,
    )

    with _state_lock:
        if len(_analyze_cache) >= CACHE_MAX_ENTRIES:
            oldest_key = min(_analyze_cache, key=lambda k: _analyze_cache[k][0])
            _analyze_cache.pop(oldest_key, None)
        _analyze_cache[key] = (now, response)

    return response


@app.post("/api/reply-loop", response_model=ReplyLoopResponse)
async def reply_loop(payload: ReplyLoopRequest):
    if not payload.reply_text or not payload.reply_text.strip():
        raise HTTPException(status_code=400, detail="Please paste the client's reply text.")
    if len(payload.reply_text.encode("utf-8")) > MAX_TEXT_BYTES:
        raise HTTPException(status_code=400, detail="Reply text exceeds the 50 KB limit.")

    merged_items, updated_count = merge_reply_into_items(
        payload.items, payload.reply_text, detected_type=payload.detected_type
    )
    brief, questions = build_brief_and_questions(
        payload.detected_type, merged_items, raw_text=payload.reply_text
    )
    ai_reply_draft = generate_client_reply_with_ai(
        payload.reply_text, payload.detected_type, merged_items, questions
    )

    return ReplyLoopResponse(
        detected_type=payload.detected_type,
        reply_text=payload.reply_text,
        items=merged_items,
        brief=brief,
        questions=questions,
        updated_count=updated_count,
        ai_reply_draft=ai_reply_draft,
    )


if FRONTEND_DIR.exists():
    app.mount("/", StaticFiles(directory=str(FRONTEND_DIR), html=True), name="frontend")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "backend.main:app",
        host="127.0.0.1",
        port=DEFAULT_PORT,
        reload=True,
        reload_dirs=[str(BACKEND_DIR), str(FRONTEND_DIR)],
        reload_includes=["*.py", "*.html", "*.css", "*.js"],
    )
