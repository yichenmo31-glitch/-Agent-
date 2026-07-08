from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pytest

from support_copilot.adapters.llm import FakeLLMClient
from support_copilot.evaluation import (
    compare_reports,
    evaluate_cases,
    judge_faithfulness,
    judge_gsb,
    load_evaluation_cases,
    save_evaluation_cases,
)
from support_copilot.models import (
    Citation,
    EvaluationCase,
    FinalResponse,
    Intent,
    PipelineAnswer,
    RouteDecision,
)


@dataclass(frozen=True)
class FakePipeline:
    answers: dict[str, PipelineAnswer]

    def answer(self, question: str) -> PipelineAnswer:
        return self.answers[question]


def make_answer(
    *,
    intent: Intent,
    text: str,
    citations: list[Citation],
    retrieved_docs: list[str],
    handoff: bool = False,
) -> PipelineAnswer:
    return PipelineAnswer(
        route=RouteDecision(intent=intent, confidence=0.9),
        response=FinalResponse(final_answer=text, citations=citations, handoff=handoff),
        retrieved_docs=retrieved_docs,
    )


def test_save_and_load_evaluation_cases_roundtrip(tmp_path: Path) -> None:
    cases = [
        EvaluationCase(
            case_id="c1",
            question="怎么安装？",
            gt_answer="安装说明",
            gt_doc="docs/install.md",
            expected_intent=Intent.ENV_TROUBLESHOOTING,
        )
    ]

    save_evaluation_cases(cases, tmp_path / "eval" / "cases.json")

    assert load_evaluation_cases(tmp_path / "eval" / "cases.json") == cases


def test_load_evaluation_cases_rejects_non_list(tmp_path: Path) -> None:
    path = tmp_path / "cases.json"
    path.write_text("{}", encoding="utf-8")

    with pytest.raises(ValueError):
        load_evaluation_cases(path)


def test_judge_gsb_and_faithfulness_parse_fake_judge() -> None:
    judge = FakeLLMClient(
        responses={
            "比较候选答案": "good",
            "判断答案是否忠实": "faithful",
        }
    )

    assert judge_gsb(judge, "q", "candidate", "reference") == "good"
    assert judge_gsb(judge, "q", "candidate", None) == "same"
    assert judge_faithfulness(judge, "candidate", ["source"]) is True
    assert judge_faithfulness(judge, "candidate", []) is False


def test_evaluate_cases_computes_metrics_and_badcases() -> None:
    cases = [
        EvaluationCase(
            case_id="ok",
            question="q1",
            gt_answer="ref",
            gt_doc="docs/install.md",
            expected_intent=Intent.ENV_TROUBLESHOOTING,
        ),
        EvaluationCase(
            case_id="bad",
            question="q2",
            gt_answer="ref",
            gt_doc="docs/error.md",
            expected_intent=Intent.CODE_ERROR_DIAGNOSIS,
        ),
    ]
    pipeline = FakePipeline(
        {
            "q1": make_answer(
                intent=Intent.ENV_TROUBLESHOOTING,
                text="good answer",
                citations=[Citation(source="docs/install.md", snippet="evidence")],
                retrieved_docs=["docs/install.md"],
            ),
            "q2": make_answer(
                intent=Intent.COURSE_QA,
                text="bad answer",
                citations=[Citation(source="docs/other.md", snippet="wrong")],
                retrieved_docs=["docs/other.md"],
                handoff=True,
            ),
        }
    )
    judge = FakeLLMClient(
        responses={
            "evidence": "faithful",
            "wrong": "unfaithful",
            "good answer": "good",
            "bad answer": "bad",
        }
    )

    report = evaluate_cases(cases, pipeline, judge, k=1)

    assert report.intent_acc == 0.5
    assert report.recall_at_k == 0.5
    assert report.hit_rate == 0.5
    assert report.gsb == {"good": 1, "same": 0, "bad": 1}
    assert report.faithfulness == 0.5
    assert report.badcase_dist["intent"] == 1
    assert report.badcase_dist["recall"] == 1
    assert report.badcase_dist["gsb_bad"] == 1
    assert report.badcase_dist["faithfulness"] == 1
    assert report.badcase_dist["handoff"] == 1
    assert len(report.details) == 2


def test_evaluate_cases_rejects_bad_k() -> None:
    with pytest.raises(ValueError):
        evaluate_cases([], FakePipeline({}), FakeLLMClient({}), k=0)


def test_compare_reports_returns_metric_deltas() -> None:
    case = EvaluationCase(case_id="c1", question="q1")
    before = evaluate_cases(
        [case],
        FakePipeline(
            {
                "q1": make_answer(
                    intent=Intent.COURSE_QA,
                    text="answer",
                    citations=[],
                    retrieved_docs=[],
                )
            }
        ),
        FakeLLMClient({"answer": "unfaithful"}),
    )
    after = evaluate_cases(
        [case],
        FakePipeline(
            {
                "q1": make_answer(
                    intent=Intent.COURSE_QA,
                    text="answer",
                    citations=[Citation(source="docs/a.md", snippet="source")],
                    retrieved_docs=["docs/a.md"],
                )
            }
        ),
        FakeLLMClient({"source": "faithful"}),
    )

    delta = compare_reports(before, after)

    assert delta["faithfulness"] == 1.0
