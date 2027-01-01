import re
from typing import Dict, List, Optional, Tuple

from backend.ai_fallback import extract_unresolved_with_ai, is_ai_enabled
from backend.rules_data import CORE_RULES, NEGATION_TOKENS, PROJECT_TYPES, VAGUE_WORDS
from backend.schemas import ExtractedItem


def tokenize_sentences_with_spans(raw_text: str) -> List[Tuple[str, int, int]]:
    """Split raw_text into sentences/lines while preserving exact [start, end] offsets."""
    spans: List[Tuple[str, int, int]] = []
    # Split on sentence-ending punctuation followed by whitespace or on newlines
    pattern = re.compile(r"[^\n.!?]+(?:[.!?]+|$)")
    for match in pattern.finditer(raw_text):
        segment = match.group(0)
        stripped = segment.strip()
        if not stripped:
            continue
        leading_ws = len(segment) - len(segment.lstrip())
        trailing_ws = len(segment) - len(segment.rstrip())
        start = match.start() + leading_ws
        end = match.end() - trailing_ws
        spans.append((raw_text[start:end], start, end))
    return spans


def detect_project_type(
    raw_text: str, manual_type: Optional[str] = None
) -> Tuple[str, bool]:
    """Classify project type from keywords.

    Returns (detected_type, needs_manual_type).
    needs_manual_type is True when there is a tie or zero keyword matches.
    """
    if manual_type and manual_type in PROJECT_TYPES:
        return manual_type, False

    lower_text = raw_text.lower()
    scores: Dict[str, int] = {}
    for ptype, info in PROJECT_TYPES.items():
        score = 0
        for kw in info["keywords"]:  # type: ignore[index]
            if re.search(rf"\b{re.escape(str(kw))}\b", lower_text):
                score += 1
        scores[ptype] = score

    max_score = max(scores.values(), default=0)
    if max_score == 0:
        return "General / Unclassified", True

    top_types = [ptype for ptype, s in scores.items() if s == max_score]
    if len(top_types) > 1:
        return top_types[0], True

    return top_types[0], False


def is_negated(raw_text: str, match_start: int, window: int = 4) -> bool:
    """Check the `window` words immediately preceding match_start for negation tokens."""
    prefix = raw_text[:match_start].lower()
    words = re.findall(r"[a-z0-9']+", prefix)
    recent_words = words[-window:] if len(words) >= window else words
    return any(w in NEGATION_TOKENS for w in recent_words)


def apply_quote_check_gate(item: ExtractedItem, raw_text: str) -> ExtractedItem:
    """Hard Quote Check Gate: Confirmed items must have an exact substring quote and valid span."""
    if item.status in ("Confirmed", "Confirmed (Excluded)"):
        if (
            not item.quote
            or item.span is None
            or len(item.span) != 2
            or item.span[0] < 0
            or item.span[1] > len(raw_text)
            or raw_text[item.span[0] : item.span[1]] != item.quote
        ):
            return ExtractedItem(
                id=item.id,
                label=item.label,
                category=item.category,
                status="Missing",
                value="To be confirmed",
                quote=None,
                span=None,
                tailored_question=item.tailored_question,
                tailored_reason=item.tailored_reason,
            )
    return item


def _contains_only_vague_words(text: str, item_id: str = "") -> bool:
    lower = text.lower()
    if "not sure" in lower or "tbd" in lower or "unsure" in lower:
        return True
    has_vague = any(re.search(rf"\b{re.escape(vw)}\b", lower) for vw in VAGUE_WORDS)
    if not has_vague:
        return False
    # If the matched snippet has no concrete numbers/dates/currency, check if it has concrete scope
    has_concrete = bool(re.search(r"(\d+|\$|€|£|₹)", lower))
    if has_concrete:
        return False
    # For deliverables with concrete qualifiers (e.g. "portfolio website for our agency"), allow Confirmed
    if item_id == "deliverable" and re.search(r"\b(?:for\s+our|for\s+a|that\s+\w+|into\s+\w+|portfolio|saas|mvp|scraper|dashboard)\b", lower):
        return False
    return True


def _evaluate_rule(rule: Dict[str, object], raw_text: str, default_category: str = "Core") -> ExtractedItem:
    """Evaluate a single rule against raw_text with negation, vague-word, and Quote Check Gate."""
    item_id = str(rule["id"])
    label = str(rule["label"])
    category = str(rule.get("category", default_category))
    tailored_question = str(rule["question"]) if "question" in rule else None
    tailored_reason = str(rule["reason"]) if "reason" in rule else None
    patterns: List[str] = rule["patterns"]  # type: ignore[assignment]

    best_match: Optional[re.Match[str]] = None
    for pat in patterns:
        m = re.search(pat, raw_text, flags=re.IGNORECASE)
        if m:
            best_match = m
            break

    if best_match is None:
        if item_id in ("deadline", "deliverable"):
            vague_pat = r"\b(?:" + "|".join(re.escape(v) for v in VAGUE_WORDS) + r")\b"
            vm = re.search(vague_pat, raw_text, flags=re.IGNORECASE)
            if vm:
                quote = raw_text[vm.start() : vm.end()]
                return ExtractedItem(
                    id=item_id,
                    label=label,
                    category=category,
                    status="Unclear",
                    value="To be confirmed",
                    quote=quote,
                    span=(vm.start(), vm.end()),
                    tailored_question=tailored_question,
                    tailored_reason=tailored_reason,
                )

        return ExtractedItem(
            id=item_id,
            label=label,
            category=category,
            status="Missing",
            value="To be confirmed",
            quote=None,
            span=None,
            tailored_question=tailored_question,
            tailored_reason=tailored_reason,
        )

    start, end = best_match.start(), best_match.end()
    quote = raw_text[start:end]

    if is_negated(raw_text, start) and "not sure" not in quote.lower():
        candidate = ExtractedItem(
            id=item_id,
            label=label,
            category=category,
            status="Confirmed (Excluded)",
            value=f"Excluded ({quote})",
            quote=quote,
            span=(start, end),
            tailored_question=tailored_question,
            tailored_reason=tailored_reason,
        )
    elif _contains_only_vague_words(quote, item_id=item_id):
        candidate = ExtractedItem(
            id=item_id,
            label=label,
            category=category,
            status="Unclear",
            value="To be confirmed",
            quote=quote,
            span=(start, end),
            tailored_question=tailored_question,
            tailored_reason=tailored_reason,
        )
    else:
        candidate = ExtractedItem(
            id=item_id,
            label=label,
            category=category,
            status="Confirmed",
            value=quote.strip(),
            quote=quote,
            span=(start, end),
            tailored_question=tailored_question,
            tailored_reason=tailored_reason,
        )

    return apply_quote_check_gate(candidate, raw_text)


def analyze_text(raw_text: str, manual_type: Optional[str] = None) -> Tuple[str, bool, List[ExtractedItem]]:
    """Run deterministic rule matching + negation + Quote Check Gate over raw_text."""
    detected_type, needs_manual = detect_project_type(raw_text, manual_type=manual_type)
    items: List[ExtractedItem] = []

    for rule in CORE_RULES:
        items.append(_evaluate_rule(rule, raw_text, default_category="Core"))

    type_info = PROJECT_TYPES.get(detected_type)
    if type_info and "rules" in type_info:
        type_rules: List[Dict[str, object]] = type_info["rules"]  # type: ignore[assignment]
        for rule in type_rules:
            items.append(_evaluate_rule(rule, raw_text, default_category="Technical Requirement"))

    # Optional Hybrid AI Fallback: only inspects Unclear/Missing items, still enforced by Quote Check Gate
    if is_ai_enabled():
        unresolved = [it for it in items if it.status in ("Unclear", "Missing")]
        ai_candidates = extract_unresolved_with_ai(raw_text, unresolved)
        if ai_candidates:
            updated_items: List[ExtractedItem] = []
            for item in items:
                cand = ai_candidates.get(item.id)
                if cand and item.status in ("Unclear", "Missing"):
                    idx = raw_text.find(cand["quote"])
                    if idx != -1:
                        promoted = ExtractedItem(
                            id=item.id,
                            label=item.label,
                            category=item.category,
                            status=cand["status"],
                            value=cand["value"],
                            quote=cand["quote"],
                            span=(idx, idx + len(cand["quote"])),
                            tailored_question=item.tailored_question,
                            tailored_reason=item.tailored_reason,
                        )
                        gated = apply_quote_check_gate(promoted, raw_text)
                        if gated.status in ("Confirmed", "Confirmed (Excluded)"):
                            updated_items.append(gated)
                            continue
                updated_items.append(item)
            items = updated_items

    return detected_type, needs_manual, items


def merge_reply_into_items(
    existing_items: List[ExtractedItem],
    reply_text: str,
    detected_type: Optional[str] = None,
) -> Tuple[List[ExtractedItem], int]:
    """Re-run rule engine + Quote Check Gate only on Unclear/Missing items against reply_text."""
    _, _, reply_items = analyze_text(reply_text, manual_type=detected_type)
    reply_by_id = {item.id: item for item in reply_items}

    merged: List[ExtractedItem] = []
    updated_count = 0

    for item in existing_items:
        if item.status in ("Unclear", "Missing"):
            candidate = reply_by_id.get(item.id)
            if candidate and candidate.status in ("Confirmed", "Confirmed (Excluded)"):
                gated = apply_quote_check_gate(candidate, reply_text)
                if gated.status in ("Confirmed", "Confirmed (Excluded)"):
                    merged.append(gated)
                    updated_count += 1
                    continue
        merged.append(item)

    return merged, updated_count
