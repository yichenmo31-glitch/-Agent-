from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime

import pytest

from support_copilot.models import (
    Citation,
    Intent,
    Issue,
    RouteDecision,
    SearchResult,
)
from support_copilot.orchestrator import AgentOrchestrator, SkillContext, SkillRegistry, SkillResult
from support_copilot.orchestrator.agent import plan_skill_names
from support_copilot.orchestrator.skills import (
    DiagnoseErrorSkill,
    DraftTicketSkill,
    LookupIssueSkill,
    SearchDocsSkill,
    classify_error,
    issue_matches,
)


@dataclass
class RecordingSkill:
    skill_name: str
    calls: list[str]
    result: SkillResult = field(default_factory=SkillResult)

    @property
    def name(self) -> str:
        return self.skill_name

    def run(self, context: SkillContext) -> SkillResult:
        self.calls.append(self.skill_name)
        return self.result


@dataclass(frozen=True)
class FakeRetriever:
    results: list[SearchResult]

    def query(self, query: str, k: int = 3) -> list[SearchResult]:
        _ = (query, k)
        return self.results


def test_skill_registry_register_get_and_names() -> None:
    registry = SkillRegistry()
    skill = RecordingSkill("search_docs", [])

    registry.register(skill)

    assert registry.get("search_docs") is skill
    assert registry.names() == ["search_docs"]
    with pytest.raises(KeyError):
        registry.get("missing")


@pytest.mark.parametrize(
    ("intent", "expected"),
    [
        (Intent.COURSE_QA, ["search_docs"]),
        (Intent.ENV_TROUBLESHOOTING, ["search_docs", "diagnose_error", "lookup_issue"]),
        (Intent.CODE_ERROR_DIAGNOSIS, ["diagnose_error", "search_docs", "lookup_issue"]),
        (Intent.CONTENT_CORRECTION, ["search_docs", "lookup_issue", "draft_ticket"]),
        (Intent.CHITCHAT_FALLBACK, []),
    ],
)
def test_plan_skill_names(intent: Intent, expected: list[str]) -> None:
    route = RouteDecision(intent=intent, confidence=0.9)

    assert plan_skill_names(route) == expected


def test_agent_orchestrator_runs_skills_in_order_and_merges() -> None:
    calls: list[str] = []
    registry = SkillRegistry()
    registry.register(
        RecordingSkill(
            "diagnose_error",
            calls,
            SkillResult(answer_points=["diagnosis"]),
        )
    )
    registry.register(
        RecordingSkill(
            "search_docs",
            calls,
            SkillResult(citations=[Citation(source="doc", snippet="hit")]),
        )
    )
    registry.register(RecordingSkill("lookup_issue", calls, SkillResult(answer_points=["issue"])))
    orchestrator = AgentOrchestrator(registry)
    route = RouteDecision(intent=Intent.CODE_ERROR_DIAGNOSIS, confidence=0.9)

    material = orchestrator.run("traceback", route)

    assert calls == ["diagnose_error", "search_docs", "lookup_issue"]
    assert material.answer_points == ["diagnosis", "issue"]
    assert material.citations[0].source == "doc"


def test_agent_orchestrator_returns_fallback_for_chitchat() -> None:
    material = AgentOrchestrator(SkillRegistry()).run(
        "你好",
        RouteDecision(intent=Intent.CHITCHAT_FALLBACK, confidence=0.9),
    )

    assert material.answer_points
    assert material.suggest_handoff is False


def test_search_docs_skill_converts_results_to_citations() -> None:
    skill = SearchDocsSkill(
        FakeRetriever([SearchResult(chunk="安装步骤", chapter_path="docs/a.md", score=0.8)])
    )
    context = SkillContext(
        query="安装",
        route=RouteDecision(intent=Intent.COURSE_QA, confidence=0.8),
    )

    result = skill.run(context)

    assert result.answer_points == ["参考 docs/a.md：安装步骤"]
    assert result.citations[0].source == "docs/a.md"
    assert result.suggest_handoff is False


def test_search_docs_skill_suggests_handoff_when_empty() -> None:
    skill = SearchDocsSkill(FakeRetriever([]))
    context = SkillContext(
        query="未知",
        route=RouteDecision(intent=Intent.COURSE_QA, confidence=0.8),
    )

    assert skill.run(context).suggest_handoff is True


def test_classify_error_and_diagnose_skill() -> None:
    assert classify_error("ModuleNotFoundError: no module named yaml") == "environment"
    assert classify_error("版本不兼容") == "version"
    assert classify_error("TypeError 参数错误") == "parameter"
    assert classify_error("Traceback error") == "code"

    result = DiagnoseErrorSkill().run(
        SkillContext(
            query="ModuleNotFoundError",
            route=RouteDecision(
                intent=Intent.CODE_ERROR_DIAGNOSIS,
                confidence=0.8,
                chapter="章节1",
            ),
        )
    )

    assert result.diagnosis is not None
    assert result.diagnosis.root_cause == "environment"
    assert result.diagnosis.related_chapter == "章节1"


def test_lookup_issue_skill_finds_related_issue() -> None:
    issue = Issue(
        issue_id="1",
        title="安装失败",
        body="缺少依赖",
        state="open",
        created_at=datetime(2025, 1, 1, tzinfo=UTC),
    )
    other = Issue(
        issue_id="2",
        title="闲聊",
        body="问候",
        state="open",
        created_at=datetime(2025, 1, 1, tzinfo=UTC),
    )

    assert issue_matches("安装依赖", issue)
    result = LookupIssueSkill([issue, other]).run(
        SkillContext(
            query="安装依赖",
            route=RouteDecision(intent=Intent.ENV_TROUBLESHOOTING, confidence=0.9),
        )
    )

    assert [citation.source for citation in result.citations] == ["issue:1"]


def test_draft_ticket_skill_only_returns_draft() -> None:
    result = DraftTicketSkill().run(
        SkillContext(
            query="章节 2 内容可能有错",
            route=RouteDecision(
                intent=Intent.CONTENT_CORRECTION,
                confidence=0.8,
                chapter="章节2",
            ),
        )
    )

    assert result.ticket_draft is not None
    assert result.ticket_draft.title == "[章节2] 用户反馈待核查"
    assert result.suggest_handoff is True
