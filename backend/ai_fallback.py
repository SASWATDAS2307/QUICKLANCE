import json
import os
import urllib.error
import urllib.request
from typing import Dict, List, Optional

from backend.schemas import ClientQuestion, ExtractedItem


def is_ai_enabled() -> bool:
    """Return True when AI integration is active (Groq key set, or explicitly enabled with Gemini/OpenAI)."""
    explicit = os.getenv("QUICKLANCE_AI_ENABLED", "").strip().lower()
    if explicit in ("0", "false", "no"):
        return False
    if os.getenv("GROQ_API_KEY"):
        return True
    if explicit in ("1", "true", "yes"):
        return bool(os.getenv("GEMINI_API_KEY") or os.getenv("OPENAI_API_KEY"))
    return False


def _call_openai_compatible(
    url: str,
    api_key: str,
    model: str,
    prompt: str,
    system_msg: str = "Return only valid JSON.",
) -> Optional[str]:
    payload = {
        "model": model,
        "temperature": 0.0,
        "messages": [
            {"role": "system", "content": system_msg},
            {"role": "user", "content": prompt},
        ],
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
            "User-Agent": "Quicklance/1.0",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        body = json.loads(resp.read().decode("utf-8"))
    choices = body.get("choices") or []
    if not choices:
        return None
    return choices[0].get("message", {}).get("content")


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
    with urllib.request.urlopen(req, timeout=15) as resp:
        body = json.loads(resp.read().decode("utf-8"))
    candidates = body.get("candidates") or []
    if not candidates:
        return None
    parts = candidates[0].get("content", {}).get("parts") or []
    return parts[0].get("text") if parts else None


def _invoke_llm(prompt: str) -> Optional[str]:
    """Call configured LLM provider (Groq preferred, then OpenAI/Gemini)."""
    groq_key = os.getenv("GROQ_API_KEY")
    openai_key = os.getenv("OPENAI_API_KEY")
    gemini_key = os.getenv("GEMINI_API_KEY")
    provider = os.getenv("QUICKLANCE_AI_PROVIDER", "").lower()

    try:
        if (provider == "groq" and groq_key) or (groq_key and provider not in ("openai", "gemini")):
            model = os.getenv("QUICKLANCE_GROQ_MODEL", "llama-3.3-70b-versatile")
            return _call_openai_compatible(
                "https://api.groq.com/openai/v1/chat/completions",
                groq_key,
                model,
                prompt,
            )
        if (provider == "openai" and openai_key) or (openai_key and not gemini_key):
            model = os.getenv("QUICKLANCE_OPENAI_MODEL", "gpt-4o-mini")
            return _call_openai_compatible(
                "https://api.openai.com/v1/chat/completions",
                openai_key,
                model,
                prompt,
            )
        if gemini_key:
            return _call_gemini(prompt, gemini_key)
    except (urllib.error.URLError, TimeoutError, ValueError, KeyError):
        return None
    return None


def _strip_json_fences(raw_text: str) -> str:
    text = raw_text.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if len(lines) >= 3:
            text = "\n".join(lines[1:-1]).strip()
    return text


def extract_unresolved_with_ai(
    raw_text: str, unresolved: List[ExtractedItem]
) -> Dict[str, Dict[str, str]]:
    """Run optional AI fallback for Unclear/Missing items; returns map keyed by item.id."""
    if not unresolved or not is_ai_enabled():
        return {}

    fields = [{"id": item.id, "label": item.label} for item in unresolved]
    prompt = (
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

    raw_json = _invoke_llm(prompt)
    if not raw_json:
        return {}

    try:
        parsed = json.loads(_strip_json_fences(raw_json))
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


def generate_questions_with_ai(
    raw_text: str,
    detected_type: str,
    items: List[ExtractedItem],
    fallback_questions: List[ClientQuestion],
) -> List[ClientQuestion]:
    """Generate query-grounded, zero-hallucination questions via Groq for Unclear/Missing items only."""
    if not raw_text.strip() or not is_ai_enabled():
        return fallback_questions

    unresolved = [i for i in items if i.status in ("Missing", "Unclear")]
    if not unresolved:
        return fallback_questions

    confirmed = [
        {"id": i.id, "label": i.label, "value": i.value}
        for i in items
        if i.status in ("Confirmed", "Confirmed (Excluded)")
    ]
    gaps = [
        {"id": i.id, "label": i.label, "status": i.status, "quote": i.quote}
        for i in unresolved
    ]

    prompt = (
        "You are a senior freelance project scoping assistant. "
        "Generate concise, polite, specific client follow-up questions ONLY for the unresolved gaps below, "
        "grounded strictly in the Client Request.\n"
        "Rules (ZERO HALLUCINATION):\n"
        "- Return a JSON array of objects with keys: item_id, priority (1-5 int), question, reason.\n"
        "- ONLY use item_id values present in Unresolved Gaps.\n"
        "- NEVER ask about items already listed in Confirmed Scope.\n"
        "- NEVER invent features, dates, budgets, or facts not in the Client Request.\n"
        "- Reference the client's actual project context from the request.\n\n"
        f"Project Type: {detected_type}\n"
        f"Confirmed Scope: {json.dumps(confirmed)}\n"
        f"Unresolved Gaps: {json.dumps(gaps)}\n\n"
        f"Client Request:\n{raw_text}"
    )

    raw_json = _invoke_llm(prompt)
    if not raw_json:
        return fallback_questions

    try:
        parsed = json.loads(_strip_json_fences(raw_json))
    except json.JSONDecodeError:
        return fallback_questions

    if not isinstance(parsed, list):
        return fallback_questions

    allowed_ids = {i.id for i in unresolved}
    by_id: Dict[str, ClientQuestion] = {}
    for entry in parsed:
        if not isinstance(entry, dict):
            continue
        item_id = entry.get("item_id")
        q_text = entry.get("question")
        reason = entry.get("reason")
        prio = entry.get("priority", 3)
        if (
            isinstance(item_id, str)
            and item_id in allowed_ids
            and isinstance(q_text, str)
            and q_text.strip()
            and isinstance(reason, str)
            and reason.strip()
        ):
            try:
                prio_int = max(1, min(5, int(prio)))
            except (TypeError, ValueError):
                prio_int = 3
            by_id[item_id] = ClientQuestion(
                priority=prio_int,
                item_id=item_id,
                question=q_text.strip(),
                reason=reason.strip(),
            )

    if not by_id:
        return fallback_questions

    # Ensure every unresolved gap still has a question (AI where valid, deterministic fallback otherwise)
    fallback_map = {q.item_id: q for q in fallback_questions}
    merged = [by_id[i.id] if i.id in by_id else fallback_map[i.id] for i in unresolved if i.id in by_id or i.id in fallback_map]
    merged.sort(key=lambda q: q.priority)
    return merged


def _build_deterministic_reply_draft(
    detected_type: str,
    items: List[ExtractedItem],
    questions: List[ClientQuestion],
) -> str:
    confirmed = [i for i in items if i.status in ("Confirmed", "Confirmed (Excluded)")]
    lines = [f"Hi! Thanks for sharing the details for your {detected_type} project.", ""]
    if confirmed:
        lines.append("Here is what I have noted from your message:")
        for item in confirmed:
            lines.append(f"- {item.label}: {item.value}")
        lines.append("")
    if questions:
        lines.append("Before I send a final timeline and quote, could you confirm a few quick details?")
        for idx, q in enumerate(questions, 1):
            lines.append(f"{idx}. {q.question}")
        lines.append("")
    lines.append("Looking forward to your reply!")
    return "\n".join(lines)


def generate_client_reply_with_ai(
    raw_text: str,
    detected_type: str,
    items: List[ExtractedItem],
    questions: List[ClientQuestion],
) -> str:
    """Send user input + rule-based output to Groq LLM to draft a copy-ready client reply."""
    fallback_draft = _build_deterministic_reply_draft(detected_type, items, questions)
    if not raw_text.strip() or not is_ai_enabled():
        return fallback_draft

    rule_summary = [
        {"label": i.label, "status": i.status, "value": i.value, "quote": i.quote}
        for i in items
    ]
    q_list = [{"priority": q.priority, "question": q.question} for q in questions]

    prompt = (
        "You are a helpful freelancer replying to a client request.\n"
        "Using ONLY the Client Request and the Rule-Based Extraction Output below, write a clear, polite, "
        "copy-ready message to send back to the client.\n"
        "Rules (ZERO HALLUCINATION):\n"
        "- Briefly acknowledge what is already confirmed (from Confirmed items).\n"
        "- Ask ONLY the unresolved questions listed below.\n"
        "- NEVER invent prices, dates, features, or promises not in the inputs.\n"
        "- Return plain text only (no markdown code fences, no JSON).\n\n"
        f"Project Type: {detected_type}\n"
        f"Rule-Based Output: {json.dumps(rule_summary)}\n"
        f"Ranked Questions: {json.dumps(q_list)}\n\n"
        f"Client Request:\n{raw_text}"
    )

    groq_key = os.getenv("GROQ_API_KEY")
    openai_key = os.getenv("OPENAI_API_KEY")
    gemini_key = os.getenv("GEMINI_API_KEY")
    provider = os.getenv("QUICKLANCE_AI_PROVIDER", "").lower()

    try:
        reply: Optional[str] = None
        if (provider == "groq" and groq_key) or (groq_key and provider not in ("openai", "gemini")):
            model = os.getenv("QUICKLANCE_GROQ_MODEL", "llama-3.3-70b-versatile")
            reply = _call_openai_compatible(
                "https://api.groq.com/openai/v1/chat/completions",
                groq_key,
                model,
                prompt,
                system_msg="Write a concise, polite, plain-text client reply. Zero hallucinations.",
            )
        elif (provider == "openai" and openai_key) or (openai_key and not gemini_key):
            model = os.getenv("QUICKLANCE_OPENAI_MODEL", "gpt-4o-mini")
            reply = _call_openai_compatible(
                "https://api.openai.com/v1/chat/completions",
                openai_key,
                model,
                prompt,
                system_msg="Write a concise, polite, plain-text client reply. Zero hallucinations.",
            )
        elif gemini_key:
            reply = _call_gemini(prompt, gemini_key)

        if reply and reply.strip():
            return reply.strip()
    except (urllib.error.URLError, TimeoutError, ValueError, KeyError):
        pass

    return fallback_draft
