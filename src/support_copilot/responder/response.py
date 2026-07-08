from __future__ import annotations

from support_copilot.config import ResponderConfig
from support_copilot.models import Citation, FinalResponse, Intent, ResponseInput


def should_handoff(
    payload: ResponseInput,
    config: ResponderConfig | None = None,
) -> tuple[bool, list[str]]:
    """判定是否转人工，并返回原因。"""

    responder_config = config or ResponderConfig()
    reasons: list[str] = []
    confidences = payload.confidences
    if (
        min(
            confidences.route_confidence,
            confidences.retrieval_confidence,
            confidences.generation_confidence,
        )
        < responder_config.min_confidence
    ):
        reasons.append("confidence")
    is_high_risk = (
        payload.intent is not None
        and _intent_value(payload.intent) in responder_config.high_risk_intents
    )
    if is_high_risk:
        reasons.append("high_risk")
    if payload.sentiment in responder_config.negative_sentiments:
        reasons.append("sentiment")
    if payload.unresolved_turns >= responder_config.unresolved_turns:
        reasons.append("unresolved_turns")
    if payload.suggest_handoff:
        reasons.append("skill_suggested")
    if _lacks_evidence(payload):
        reasons.append("no_evidence")
    return bool(reasons), reasons


def build_handoff_summary(payload: ResponseInput, reasons: list[str]) -> str:
    """打包转人工摘要。"""

    citation_sources = ", ".join(citation.source for citation in payload.citations) or "无"
    diagnosis = payload.diagnosis.root_cause if payload.diagnosis is not None else "无"
    tried = "；".join(payload.answer_points) if payload.answer_points else "无"
    return (
        f"转人工原因：{', '.join(reasons)}\n"
        f"已尝试素材：{tried}\n"
        f"检索来源：{citation_sources}\n"
        f"诊断结果：{diagnosis}"
    )


def synthesize_response(
    payload: ResponseInput,
    config: ResponderConfig | None = None,
) -> FinalResponse:
    """合成最终回答并附带转人工决策。"""

    handoff, reasons = should_handoff(payload, config=config)
    if "no_evidence" in reasons:
        final_answer = "我暂时没有足够证据直接回答这个问题，已整理上下文交给人工继续处理。"
    else:
        final_answer = _compose_answer(payload.answer_points, payload.citations)
    return FinalResponse(
        final_answer=final_answer,
        citations=payload.citations,
        handoff=handoff,
        handoff_summary=build_handoff_summary(payload, reasons) if handoff else None,
    )


def _compose_answer(answer_points: list[str], citations: list[Citation]) -> str:
    points = "\n".join(f"- {point}" for point in answer_points)
    if not citations:
        return points
    sources = "\n".join(
        f"[{index}] {citation.source}" for index, citation in enumerate(citations, start=1)
    )
    return f"{points}\n\n参考来源：\n{sources}"


def _lacks_evidence(payload: ResponseInput) -> bool:
    return not payload.citations and payload.diagnosis is None


def _intent_value(intent: Intent) -> str:
    return intent.value
