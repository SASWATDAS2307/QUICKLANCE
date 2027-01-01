from typing import Dict, List, Tuple

from backend.ai_fallback import generate_questions_with_ai
from backend.rules_data import PROJECT_TYPES
from backend.schemas import ClientQuestion, ExtractedItem

QUESTION_TEMPLATES: Dict[str, Tuple[int, str, str]] = {
    "deliverable": (
        1,
        "What exact deliverable(s) and features should be included in the final handoff?",
        "Core deliverable scope was not clearly specified.",
    ),
    "definition_of_done": (
        1,
        "What are the acceptance criteria or 'Definition of Done' for this project?",
        "No concrete completion or acceptance criteria were stated.",
    ),
    "constraints": (
        1,
        "Are there any technical, platform, or compliance constraints we must follow?",
        "Project constraints were not mentioned.",
    ),
    "deadline": (
        2,
        "What is the exact target deadline (date and time) for delivery?",
        "No specific deadline date or timeframe was confirmed.",
    ),
    "client_input": (
        3,
        "What assets, content, credentials, or sample data will you provide before we start?",
        "Required client-supplied inputs were not specified.",
    ),
    "budget_payment": (
        4,
        "What is your target budget and preferred payment structure (fixed vs. milestone)?",
        "Budget or payment terms were not confirmed.",
    ),
    "final_approver": (
        4,
        "Who will be the final approver signing off on the completed work?",
        "Final approver / decision-maker was not identified.",
    ),
}


def _get_type_question_templates(detected_type: str) -> Dict[str, Tuple[int, str, str]]:
    templates: Dict[str, Tuple[int, str, str]] = {}
    type_info = PROJECT_TYPES.get(detected_type)
    if not type_info or "rules" not in type_info:
        return templates
    for rule in type_info["rules"]:  # type: ignore[attr-defined]
        templates[str(rule["id"])] = (
            int(rule.get("priority", 3)),
            str(rule["question"]),
            str(rule["reason"]),
        )
    return templates


def build_brief_and_questions(
    detected_type: str,
    items: List[ExtractedItem],
    raw_text: str = "",
) -> Tuple[str, List[ClientQuestion]]:
    """Build a quote-verified draft brief grouped into Core & Type-Specific sections, plus ranked questions."""
    core_items = [i for i in items if i.category == "Core"]
    type_items = [i for i in items if i.category != "Core"]

    lines: List[str] = [
        f"Project Type: {detected_type}",
        "",
        "--- Core Scope ---",
    ]
    for item in core_items:
        val = item.value if item.status in ("Confirmed", "Confirmed (Excluded)") else "To be confirmed"
        lines.append(f"{item.label}: {val}")

    if type_items:
        lines.append("")
        lines.append(f"--- Type-Specific Requirements & Features ({detected_type}) ---")
        for item in type_items:
            val = item.value if item.status in ("Confirmed", "Confirmed (Excluded)") else "To be confirmed"
            lines.append(f"[{item.category}] {item.label}: {val}")

    lines.append("")
    lines.append("--- Deliverables Checklist (Core Scope) ---")
    for item in core_items:
        mark = "[x]" if item.status in ("Confirmed", "Confirmed (Excluded)") else "[ ]"
        lines.append(f"{mark} {item.label}: {item.value}")

    if type_items:
        lines.append("")
        lines.append(f"--- Deliverables Checklist ({detected_type} Requirements & Features) ---")
        for item in type_items:
            mark = "[x]" if item.status in ("Confirmed", "Confirmed (Excluded)") else "[ ]"
            lines.append(f"{mark} [{item.category}] {item.label}: {item.value}")

    all_templates = {**QUESTION_TEMPLATES, **_get_type_question_templates(detected_type)}

    by_id = {i.id: i for i in items}
    deliverable_ctx = ""
    deliv = by_id.get("deliverable")
    if deliv and deliv.quote:
        deliverable_ctx = deliv.quote.strip()

    questions: List[ClientQuestion] = []
    for item in items:
        if item.status in ("Missing", "Unclear"):
            priority, q_text, reason = all_templates.get(
                item.id,
                (
                    5,
                    item.tailored_question or f"Could you clarify the {item.label.lower()}?",
                    item.tailored_reason or f"{item.label} is currently {item.status.lower()}.",
                ),
            )
            if item.tailored_question:
                q_text = item.tailored_question
            if item.status == "Unclear" and item.quote:
                if item.id == "budget_payment":
                    q_text = f"You mentioned '{item.quote}' — do you have a rough budget range or prefer a fixed vs. hourly estimate?"
                elif item.id == "deadline":
                    q_text = f"You noted '{item.quote}' for the timeline — what target delivery date are you aiming for?"
                reason = f"Unclear phrasing detected ('{item.quote}'); needs concrete confirmation."
            elif item.tailored_reason:
                reason = item.tailored_reason

            # Ground generic core questions in the actual deliverable mentioned in the message
            if item.id == "definition_of_done" and deliverable_ctx and item.status == "Missing":
                q_text = f"For '{deliverable_ctx}', what specific outcomes or features must work before handoff?"
            elif item.id == "client_input" and deliverable_ctx and item.status == "Missing":
                q_text = f"For '{deliverable_ctx}', what content, branding, or access credentials will you share?"

            questions.append(
                ClientQuestion(
                    priority=priority,
                    item_id=item.id,
                    question=q_text,
                    reason=reason,
                )
            )

    questions.sort(key=lambda q: q.priority)
    if raw_text:
        questions = generate_questions_with_ai(raw_text, detected_type, items, questions)
    return "\n".join(lines), questions
