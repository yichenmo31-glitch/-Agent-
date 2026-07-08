from __future__ import annotations

from support_copilot.config import ResponderConfig
from support_copilot.models import (
    Citation,
    ConfidenceBundle,
    Diagnosis,
    Intent,
    ResponseInput,
)
from support_copilot.responder import build_handoff_summary, should_handoff, synthesize_response


def make_payload(
    *,
    route: float = 0.9,
    retrieval: float = 0.9,
    generation: float = 0.9,
    citations: list[Citation] | None = None,
    diagnosis: Diagnosis | None = None,
    suggest_handoff: bool = False,
    intent: Intent | None = Intent.COURSE_QA,
    sentiment: str = "neutral",
    unresolved_turns: int = 0,
) -> ResponseInput:
    return ResponseInput(
        answer_points=["先检查安装步骤。"],
        citations=(
            citations if citations is not None else [Citation(source="docs/a.md", snippet="安装")]
        ),
        diagnosis=diagnosis,
        suggest_handoff=suggest_handoff,
        confidences=ConfidenceBundle(
            route_confidence=route,
            retrieval_confidence=retrieval,
            generation_confidence=generation,
        ),
        intent=intent,
        sentiment=sentiment,
        unresolved_turns=unresolved_turns,
    )


def test_should_handoff_false_when_all_rules_clear() -> None:
    handoff, reasons = should_handoff(make_payload())

    assert handoff is False
    assert reasons == []


def test_should_handoff_on_low_confidence() -> None:
    handoff, reasons = should_handoff(make_payload(retrieval=0.2))

    assert handoff is True
    assert reasons == ["confidence"]


def test_should_handoff_on_high_risk_intent() -> None:
    handoff, reasons = should_handoff(make_payload(intent=Intent.CONTENT_CORRECTION))

    assert handoff is True
    assert "high_risk" in reasons


def test_should_handoff_on_sentiment_and_unresolved_turns() -> None:
    handoff, reasons = should_handoff(
        make_payload(sentiment="angry", unresolved_turns=3),
        ResponderConfig(unresolved_turns=3),
    )

    assert handoff is True
    assert "sentiment" in reasons
    assert "unresolved_turns" in reasons


def test_should_handoff_on_skill_suggestion() -> None:
    handoff, reasons = should_handoff(make_payload(suggest_handoff=True))

    assert handoff is True
    assert reasons == ["skill_suggested"]


def test_should_handoff_on_no_evidence() -> None:
    handoff, reasons = should_handoff(make_payload(citations=[], diagnosis=None))

    assert handoff is True
    assert "no_evidence" in reasons


def test_diagnosis_counts_as_evidence_for_error_case() -> None:
    handoff, reasons = should_handoff(
        make_payload(citations=[], diagnosis=Diagnosis(root_cause="environment"))
    )

    assert handoff is False
    assert reasons == []


def test_build_handoff_summary_includes_attempts_sources_and_diagnosis() -> None:
    payload = make_payload(diagnosis=Diagnosis(root_cause="version"))

    summary = build_handoff_summary(payload, ["confidence"])

    assert "confidence" in summary
    assert "docs/a.md" in summary
    assert "version" in summary


def test_synthesize_response_with_citations() -> None:
    response = synthesize_response(make_payload())

    assert response.handoff is False
    assert "参考来源" in response.final_answer
    assert response.citations[0].source == "docs/a.md"
    assert response.handoff_summary is None


def test_synthesize_response_with_no_evidence_handoff() -> None:
    response = synthesize_response(make_payload(citations=[], diagnosis=None))

    assert response.handoff is True
    assert "没有足够证据" in response.final_answer
    assert response.handoff_summary is not None
