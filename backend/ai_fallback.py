import json
import os
import urllib.error
import urllib.request
from typing import Dict, List, Optional

from backend.schemas import ExtractedItem


def is_ai_enabled() -> bool:
    """Return True when hybrid AI fallback is explicitly enabled and an API key is set."""
    if os.getenv("QUICKLANCE_AI_ENABLED", "0").strip() not in ("1", "true", "TRUE", "yes"):
        return False
    return bool(os.getenv("GEMINI_API_KEY") or os.getenv("OPENAI_API_KEY"))


def _build_prompt(raw_text: str, unresolved: List[ExtractedItem]) -> str:
    fields = [{"id": item.id, "label": item.label} for item in unresolved]
    return (
        "You are a strict scope extraction assistant. "
        "Given the client request below, extract ONLY items that are explicitly stated in the text.\n"
        "Return a JSON array of objects with keys: id, status, value, quote.\n"
        "Rules:\n"
        "- status must be 'Confirmed' or 'Confirmed (Excluded)'.\n"
        "- quote MUST be an exact, verbatim, case-sensitive substring copied from the client request.\n"
        "- If an item is not clearly stated, omit it.\n\n"
        f"Missing/Unclear fields to check: {json.dumps(fields)}\n\n"
        f"Client Request:\n{raw_text}"
    )


def _call_gemini(prompt: str, api_key: str) -> Optional[str]:
    model = os.getenv("QUICKLANCE_GEMINI_MODEL", "gemini-2.5-flash")
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"responseMimeType": "application/json", "temperature": 0.0},
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=12) as resp:
        body = json.loads(resp.read().decode("utf-8"))
    candidates = body.get("candidates") or []
    if not candidates:
        return None
    parts = candidates[0].get("content", {}).get("parts") or []
    return parts[0].get("text") if parts else None


def _call_openai(prompt: str, api_key: str) -> Optional[str]:
    model = os.getenv("QUICKLANCE_OPENAI_MODEL", "gpt-4o-mini")
    url = "https://api.openai.com/v1/chat/completions"
    payload = {
        "model": model,
        "temperature": 0.0,
        "messages": [
            {"role": "system", "content": "Return only valid JSON."},
            {"role": "user", "content": prompt},
        ],
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=12) as resp:
        body = json.loads(resp.read().decode("utf-8"))
    choices = body.get("choices") or []
    if not choices:
        return None
    return choices[0].get("message", {}).get("content")


def extract_unresolved_with_ai(
    raw_text: str, unresolved: List[ExtractedItem]
) -> Dict[str, Dict[str, str]]:
    """Run optional AI fallback for Unclear/Missing items; returns map keyed by item.id."""
    if not unresolved or not is_ai_enabled():
        return {}

    prompt = _build_prompt(raw_text, unresolved)
    raw_json: Optional[str] = None
    try:
        gemini_key = os.getenv("GEMINI_API_KEY")
        openai_key = os.getenv("OPENAI_API_KEY")
        provider = os.getenv("QUICKLANCE_AI_PROVIDER", "").lower()

        if (provider == "openai" and openai_key) or (not gemini_key and openai_key):
            raw_json = _call_openai(prompt, openai_key)
        elif gemini_key:
            raw_json = _call_gemini(prompt, gemini_key)
    except (urllib.error.URLError, TimeoutError, ValueError, KeyError):
        return {}

    if not raw_json:
        return {}

    try:
        parsed = json.loads(raw_json)
    except json.JSONDecodeError:
        return {}

    if not isinstance(parsed, list):
        return {}

    results: Dict[str, Dict[str, str]] = {}
    for entry in parsed:
        if not isinstance(entry, dict):
            continue
        item_id = entry.get("id")
        quote = entry.get("quote")
        value = entry.get("value")
        status = entry.get("status", "Confirmed")
        if (
            isinstance(item_id, str)
            and isinstance(quote, str)
            and quote
            and status in ("Confirmed", "Confirmed (Excluded)")
        ):
            results[item_id] = {
                "status": status,
                "value": str(value or quote).strip(),
                "quote": quote,
            }
    return results
