import io
import json
from pathlib import Path

from fastapi.testclient import TestClient
from pypdf import PdfWriter

from backend.engine import analyze_text, apply_quote_check_gate
from backend.main import app
from backend.schemas import ExtractedItem

SAMPLES_PATH = Path(__file__).parent / "samples.json"
client = TestClient(app)


def load_samples():
    with open(SAMPLES_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def test_quote_check_gate_blocks_hallucinations():
    raw_text = "Build a website by Friday."
    fake_item = ExtractedItem(
        id="budget_payment",
        label="Budget / Payment",
        status="Confirmed",
        value="$5000",
        quote="$5000",
        span=(0, 5),
    )
    gated = apply_quote_check_gate(fake_item, raw_text)
    assert gated.status == "Missing"
    assert gated.quote is None
    assert gated.span is None


def test_samples_precision_recall_and_quote_gate():
    samples = load_samples()
    assert len(samples) >= 15

    total_tp = 0
    total_fp = 0
    total_fn = 0

    for sample in samples:
        raw_text = sample["text"]
        detected_type, _, items = analyze_text(raw_text)

        # Quote Check Gate must hold 100% of the time
        for item in items:
            if item.status.startswith("Confirmed"):
                assert item.quote is not None
                assert item.span is not None
                start, end = item.span
                assert raw_text[start:end] == item.quote

        predicted_confirmed = {
            item.id
            for item in items
            if item.category == "Core" and item.status.startswith("Confirmed")
        }
        expected_confirmed = set(sample["expected_confirmed"])

        tp = len(predicted_confirmed & expected_confirmed)
        fp = len(predicted_confirmed - expected_confirmed)
        fn = len(expected_confirmed - predicted_confirmed)

        total_tp += tp
        total_fp += fp
        total_fn += fn

    precision = total_tp / (total_tp + total_fp) if (total_tp + total_fp) else 1.0
    recall = total_tp / (total_tp + total_fn) if (total_tp + total_fn) else 1.0

    assert precision >= 0.95, f"Precision {precision:.2%} below 95%"
    assert recall >= 0.85, f"Recall {recall:.2%} below 85%"


def test_negation_handling():
    text = "Build a Python script. No payment needed upfront."
    _, _, items = analyze_text(text)
    budget_item = next(i for i in items if i.id == "budget_payment")
    assert budget_item.status == "Confirmed (Excluded)"
    assert budget_item.quote in text


def test_edge_cases_api():
    # Empty input
    resp_empty = client.post("/api/analyze", data={"text": "   "})
    assert resp_empty.status_code == 400

    # Oversized text (> 50 KB)
    resp_big = client.post("/api/analyze", data={"text": "x" * 55000})
    assert resp_big.status_code == 400

    # Blank / image-only PDF (< 20 chars)
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    buf = io.BytesIO()
    writer.write(buf)
    buf.seek(0)

    resp_pdf = client.post(
        "/api/analyze",
        files={"file": ("scan.pdf", buf.read(), "application/pdf")},
    )
    assert resp_pdf.status_code == 400
    assert "scanned" in resp_pdf.json()["detail"].lower()


def test_reply_loop_api():
    initial_resp = client.post(
        "/api/analyze",
        data={"text": "Build a bakery website by Friday."},
    )
    assert initial_resp.status_code == 200
    initial_data = initial_resp.json()

    reply_text = "Budget is $750 and final approver is Elena."
    loop_resp = client.post(
        "/api/reply-loop",
        json={
            "detected_type": initial_data["detected_type"],
            "items": initial_data["items"],
            "reply_text": reply_text,
        },
    )
    assert loop_resp.status_code == 200
    loop_data = loop_resp.json()
    assert loop_data["updated_count"] >= 2

    items_by_id = {i["id"]: i for i in loop_data["items"]}
    assert items_by_id["budget_payment"]["status"] == "Confirmed"
    assert items_by_id["budget_payment"]["quote"] in reply_text
    assert items_by_id["final_approver"]["status"] == "Confirmed"
    assert items_by_id["final_approver"]["quote"] in reply_text


def test_type_specific_rules_and_manual_type_switching():
    from backend.brief_builder import build_brief_and_questions

    text = "Need a fast solution by Friday for $500. Must run on H100 with FP16 and PyTorch, or include a menu page on Vercel."

    web_type, _, web_items = analyze_text(text, manual_type="Website")
    cuda_type, _, cuda_items = analyze_text(text, manual_type="CUDA/GPU")
    audio_type, _, audio_items = analyze_text(text, manual_type="Audio Transcript")

    assert web_type == "Website"
    assert cuda_type == "CUDA/GPU"
    assert audio_type == "Audio Transcript"

    web_ids = {i.id for i in web_items}
    cuda_ids = {i.id for i in cuda_items}
    audio_ids = {i.id for i in audio_items}

    assert "web_pages_sections" in web_ids
    assert "cuda_target_arch" in cuda_ids
    assert "audio_format_duration" in audio_ids
    assert web_ids != cuda_ids != audio_ids

    # 100% of Confirmed type-specific items must pass the Quote Check Gate
    for items in (web_items, cuda_items, audio_items):
        for item in items:
            if item.status.startswith("Confirmed"):
                assert item.quote is not None
                assert item.span is not None
                start, end = item.span
                assert text[start:end] == item.quote

    # Brief grouping & tailored questions for missing type-specific items
    audio_brief, audio_questions = build_brief_and_questions(audio_type, audio_items)
    assert "--- Core Scope ---" in audio_brief
    assert "--- Type-Specific Requirements & Features (Audio Transcript) ---" in audio_brief
    audio_q_ids = {q.item_id for q in audio_questions}
    assert "audio_format_duration" in audio_q_ids
    assert "audio_speakers_timestamps" in audio_q_ids


def test_saas_mvp_definition_of_done_and_one_page():
    text = (
        "Just need a quick, simple 1-page MVP site for our SaaS tool in 4 days. "
        "Also users must be able to sign up, manage Stripe subscriptions, invite team members, and export PDF analytics"
    )
    detected_type, needs_manual, items = analyze_text(text)
    assert detected_type == "Website"
    assert needs_manual is False

    by_id = {i.id: i for i in items}
    assert by_id["definition_of_done"].status == "Confirmed"
    assert "sign up" in by_id["definition_of_done"].quote
    assert by_id["deadline"].status == "Confirmed"
    assert by_id["web_pages_sections"].status == "Confirmed"
    assert by_id["web_pages_sections"].quote == "1-page"


def test_multi_domain_agency_scraper_query():
    from backend.brief_builder import build_brief_and_questions

    text = (
        "We want a simple portfolio website for our agency plus a Python script that "
        "scrapes leads from directories into a CSV every morning. Not sure about the exact budget yet, "
        "let's keep it quick and clean."
    )
    dt, _, items = analyze_text(text)
    by_id = {i.id: i for i in items}

    assert by_id["deliverable"].status == "Confirmed"
    assert by_id["definition_of_done"].status == "Confirmed"
    assert "scrapes leads" in by_id["definition_of_done"].quote
    assert by_id["budget_payment"].status == "Unclear"

    _, questions = build_brief_and_questions(dt, items)
    q_ids = {q.item_id for q in questions}
    assert "definition_of_done" not in q_ids
    budget_q = next(q for q in questions if q.item_id == "budget_payment")
    assert "not sure about the exact budget" in budget_q.question.lower()
