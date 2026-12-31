import os
from pathlib import Path
from typing import Optional
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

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
DEFAULT_PORT = int(os.getenv("PORT", "1863"))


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
    return {"status": "ok"}


@app.get("/api/dev/version")
def dev_version():
    return {"version": _get_watch_signature()}


@app.post("/api/analyze", response_model=AnalyzeResponse)
async def analyze_request(
    text: Optional[str] = Form(default=None),
    file: Optional[UploadFile] = File(default=None),
    manual_type: Optional[str] = Form(default=None),
):
    raw_text = await extract_input_text(text=text, file=file)
    detected_type, needs_manual, items = analyze_text(raw_text, manual_type=manual_type)
    brief, questions = build_brief_and_questions(detected_type, items)

    return AnalyzeResponse(
        original_text=raw_text,
        detected_type=detected_type,
        needs_manual_type=needs_manual,
        items=items,
        brief=brief,
        questions=questions,
    )


@app.post("/api/reply-loop", response_model=ReplyLoopResponse)
async def reply_loop(payload: ReplyLoopRequest):
    if not payload.reply_text or not payload.reply_text.strip():
        raise HTTPException(status_code=400, detail="Please paste the client's reply text.")
    if len(payload.reply_text.encode("utf-8")) > MAX_TEXT_BYTES:
        raise HTTPException(status_code=400, detail="Reply text exceeds the 50 KB limit.")

    merged_items, updated_count = merge_reply_into_items(
        payload.items, payload.reply_text, detected_type=payload.detected_type
    )
    brief, questions = build_brief_and_questions(payload.detected_type, merged_items)

    return ReplyLoopResponse(
        detected_type=payload.detected_type,
        reply_text=payload.reply_text,
        items=merged_items,
        brief=brief,
        questions=questions,
        updated_count=updated_count,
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
