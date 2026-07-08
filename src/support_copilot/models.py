from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field


class SupportCopilotModel(BaseModel):
    """基础模型，统一打开赋值校验。"""

    model_config = {"validate_assignment": True, "use_enum_values": False}


class Document(SupportCopilotModel):
    doc_id: str
    chapter_path: str
    text: str


class Issue(SupportCopilotModel):
    issue_id: str
    title: str
    body: str
    chapter_label: str | None = None
    state: str
    resolution: str | None = None
    created_at: datetime


class IngestionResult(SupportCopilotModel):
    documents: list[Document]
    issues: list[Issue]


class SearchResult(SupportCopilotModel):
    chunk: str
    chapter_path: str
    score: float
    doc_id: str | None = None


class Intent(StrEnum):
    COURSE_QA = "course_qa"
    ENV_TROUBLESHOOTING = "env_troubleshooting"
    CODE_ERROR_DIAGNOSIS = "code_error_diagnosis"
    CONTENT_CORRECTION = "content_correction"
    CHITCHAT_FALLBACK = "chitchat_fallback"


class RouteDecision(SupportCopilotModel):
    intent: Intent
    chapter: str | None = None
    confidence: float = Field(ge=0.0, le=1.0)
    need_handoff_check: bool = False


class Citation(SupportCopilotModel):
    source: str
    snippet: str
    score: float = Field(default=0.0)


class Diagnosis(SupportCopilotModel):
    root_cause: str
    related_chapter: str | None = None
    fix_suggestions: list[str] = Field(default_factory=list)


class TicketDraft(SupportCopilotModel):
    title: str
    body: str
    labels: list[str] = Field(default_factory=list)
    metadata: dict[str, str] = Field(default_factory=dict)


class AnswerMaterial(SupportCopilotModel):
    answer_points: list[str]
    citations: list[Citation] = Field(default_factory=list)
    diagnosis: Diagnosis | None = None
    suggest_handoff: bool = False
    ticket_draft: TicketDraft | None = None


class ConfidenceBundle(SupportCopilotModel):
    route_confidence: float = Field(ge=0.0, le=1.0)
    retrieval_confidence: float = Field(ge=0.0, le=1.0)
    generation_confidence: float = Field(ge=0.0, le=1.0)


class ResponseInput(SupportCopilotModel):
    answer_points: list[str]
    citations: list[Citation] = Field(default_factory=list)
    diagnosis: Diagnosis | None = None
    suggest_handoff: bool = False
    confidences: ConfidenceBundle
    intent: Intent | None = None
    sentiment: str = "neutral"
    unresolved_turns: int = 0


class FinalResponse(SupportCopilotModel):
    final_answer: str
    citations: list[Citation] = Field(default_factory=list)
    handoff: bool = False
    handoff_summary: str | None = None


class ConversationRecord(SupportCopilotModel):
    conversation_id: str
    turn_id: str
    user_query: str
    route: RouteDecision
    material: AnswerMaterial
    response: FinalResponse
    created_at: datetime
    metadata: dict[str, str] = Field(default_factory=dict)


class EvaluationCase(SupportCopilotModel):
    case_id: str
    question: str
    gt_answer: str | None = None
    gt_doc: str | None = None
    expected_intent: Intent | None = None


class PipelineAnswer(SupportCopilotModel):
    route: RouteDecision
    response: FinalResponse
    retrieved_docs: list[str] = Field(default_factory=list)


class EvaluationDetail(SupportCopilotModel):
    case_id: str
    question: str
    expected_intent: Intent | None
    predicted_intent: Intent
    hit: bool
    recall_hit: bool
    gsb: str
    faithful: bool
    raw: dict[str, Any] = Field(default_factory=dict)


class EvaluationReport(SupportCopilotModel):
    intent_acc: float
    recall_at_k: float
    hit_rate: float
    gsb: dict[str, int]
    faithfulness: float
    badcase_dist: dict[str, int]
    details: list[EvaluationDetail]
