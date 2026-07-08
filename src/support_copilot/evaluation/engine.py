from __future__ import annotations

import json
from pathlib import Path
from typing import Protocol

from support_copilot.adapters.llm import LLMClient
from support_copilot.models import (
    EvaluationCase,
    EvaluationDetail,
    EvaluationReport,
    PipelineAnswer,
)


class QAPipeline(Protocol):
    """M3->M4->M5 组合后的统一问答入口。"""

    def answer(self, question: str) -> PipelineAnswer:
        """回答评估问题。"""


def save_evaluation_cases(cases: list[EvaluationCase], path: Path) -> None:
    """保存版本化评估集。"""

    path.parent.mkdir(parents=True, exist_ok=True)
    payload = [case.model_dump(mode="json") for case in cases]
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def load_evaluation_cases(path: Path) -> list[EvaluationCase]:
    """读取版本化评估集。"""

    raw = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, list):
        raise ValueError("evaluation cases must be a list")
    return [EvaluationCase.model_validate(item) for item in raw]


def judge_gsb(judge: LLMClient, question: str, candidate: str, reference: str | None) -> str:
    """用 judge 输出 good/same/bad。"""

    if reference is None:
        return "same"
    response = judge.complete(
        "比较候选答案与参考答案，返回 good/same/bad。\n"
        f"问题：{question}\n候选：{candidate}\n参考：{reference}"
    )
    lowered = response.strip().lower()
    if "good" in lowered:
        return "good"
    if "bad" in lowered:
        return "bad"
    return "same"


def judge_faithfulness(judge: LLMClient, candidate: str, sources: list[str]) -> bool:
    """用 judge 判断答案是否忠实于证据。"""

    if not sources:
        return False
    response = judge.complete(
        "判断答案是否忠实于证据，返回 faithful/unfaithful。\n"
        f"答案：{candidate}\n证据：{json.dumps(sources, ensure_ascii=False)}"
    )
    return "unfaithful" not in response.strip().lower()


def evaluate_cases(
    cases: list[EvaluationCase],
    pipeline: QAPipeline,
    judge: LLMClient,
    k: int = 3,
) -> EvaluationReport:
    """在固定评估集上计算完整指标。"""

    if k <= 0:
        raise ValueError("k must be positive")
    details: list[EvaluationDetail] = []
    gsb_counts = {"good": 0, "same": 0, "bad": 0}
    badcase_dist: dict[str, int] = {}
    for case in cases:
        answer = pipeline.answer(case.question)
        expected_intent = case.expected_intent
        intent_ok = expected_intent is None or answer.route.intent is expected_intent
        recall_hit = _recall_hit(case.gt_doc, answer.retrieved_docs, k)
        hit = _response_hit(case.gt_doc, answer)
        gsb = judge_gsb(judge, case.question, answer.response.final_answer, case.gt_answer)
        faithful = judge_faithfulness(
            judge,
            answer.response.final_answer,
            [citation.snippet for citation in answer.response.citations],
        )
        gsb_counts[gsb] += 1
        reasons = _badcase_reasons(intent_ok, recall_hit, gsb, faithful, answer.response.handoff)
        for reason in reasons:
            badcase_dist[reason] = badcase_dist.get(reason, 0) + 1
        details.append(
            EvaluationDetail(
                case_id=case.case_id,
                question=case.question,
                expected_intent=expected_intent,
                predicted_intent=answer.route.intent,
                hit=hit,
                recall_hit=recall_hit,
                gsb=gsb,
                faithful=faithful,
                raw={"badcase_reasons": reasons, "gt_doc_missing": case.gt_doc is None},
            )
        )
    return EvaluationReport(
        intent_acc=_intent_accuracy(details),
        recall_at_k=_mean([detail.recall_hit for detail in details if _case_has_gt_doc(detail)]),
        hit_rate=_mean([detail.hit for detail in details if _case_has_gt_doc(detail)]),
        gsb=gsb_counts,
        faithfulness=_mean([detail.faithful for detail in details]),
        badcase_dist=badcase_dist,
        details=details,
    )


def compare_reports(before: EvaluationReport, after: EvaluationReport) -> dict[str, float]:
    """对比改动前后核心指标。"""

    return {
        "intent_acc": after.intent_acc - before.intent_acc,
        "recall_at_k": after.recall_at_k - before.recall_at_k,
        "hit_rate": after.hit_rate - before.hit_rate,
        "faithfulness": after.faithfulness - before.faithfulness,
    }


def _recall_hit(gt_doc: str | None, retrieved_docs: list[str], k: int) -> bool:
    if gt_doc is None:
        return True
    return gt_doc in retrieved_docs[:k]


def _response_hit(gt_doc: str | None, answer: PipelineAnswer) -> bool:
    if gt_doc is None:
        return True
    return any(citation.source == gt_doc for citation in answer.response.citations)


def _badcase_reasons(
    intent_ok: bool,
    recall_hit: bool,
    gsb: str,
    faithful: bool,
    handoff: bool,
) -> list[str]:
    reasons: list[str] = []
    if not intent_ok:
        reasons.append("intent")
    if not recall_hit:
        reasons.append("recall")
    if gsb == "bad":
        reasons.append("gsb_bad")
    if not faithful:
        reasons.append("faithfulness")
    if handoff:
        reasons.append("handoff")
    return reasons


def _intent_accuracy(details: list[EvaluationDetail]) -> float:
    relevant = [detail for detail in details if detail.expected_intent is not None]
    if not relevant:
        return 0.0
    correct = [
        detail
        for detail in relevant
        if detail.expected_intent is not None and detail.predicted_intent is detail.expected_intent
    ]
    return len(correct) / len(relevant)


def _case_has_gt_doc(detail: EvaluationDetail) -> bool:
    return detail.raw.get("gt_doc_missing") is not True


def _mean(values: list[bool]) -> float:
    if not values:
        return 0.0
    return sum(1 for value in values if value) / len(values)
