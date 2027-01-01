from typing import List, Optional, Tuple
from pydantic import BaseModel, Field


class ExtractedItem(BaseModel):
    id: str
    label: str
    category: str = "Core"
    status: str  # "Confirmed", "Confirmed (Excluded)", "Unclear", "Missing"
    value: str
    quote: Optional[str] = None
    span: Optional[Tuple[int, int]] = None
    tailored_question: Optional[str] = None
    tailored_reason: Optional[str] = None


class ClientQuestion(BaseModel):
    priority: int
    item_id: str
    question: str
    reason: str


class AnalyzeResponse(BaseModel):
    original_text: str
    detected_type: str
    needs_manual_type: bool = False
    items: List[ExtractedItem] = Field(default_factory=list)
    brief: str
    questions: List[ClientQuestion] = Field(default_factory=list)
    ai_reply_draft: str = ""


class ReplyLoopRequest(BaseModel):
    detected_type: str
    items: List[ExtractedItem]
    reply_text: str


class ReplyLoopResponse(BaseModel):
    detected_type: str
    reply_text: str
    items: List[ExtractedItem]
    brief: str
    questions: List[ClientQuestion]
    updated_count: int
    ai_reply_draft: str = ""
