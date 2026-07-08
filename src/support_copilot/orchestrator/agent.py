from __future__ import annotations

from support_copilot.models import AnswerMaterial, Intent, RouteDecision
from support_copilot.orchestrator.registry import SkillContext, SkillRegistry, SkillResult


def plan_skill_names(route: RouteDecision) -> list[str]:
    """按意图规划 skill 调用顺序。"""

    plans: dict[Intent, list[str]] = {
        Intent.COURSE_QA: ["search_docs"],
        Intent.ENV_TROUBLESHOOTING: ["search_docs", "diagnose_error", "lookup_issue"],
        Intent.CODE_ERROR_DIAGNOSIS: ["diagnose_error", "search_docs", "lookup_issue"],
        Intent.CONTENT_CORRECTION: ["search_docs", "lookup_issue", "draft_ticket"],
        Intent.CHITCHAT_FALLBACK: [],
    }
    return plans[route.intent]


class AgentOrchestrator:
    """按路由结果编排 skill，汇总答案素材。"""

    def __init__(self, registry: SkillRegistry) -> None:
        self._registry = registry

    def run(self, query: str, route: RouteDecision) -> AnswerMaterial:
        """执行规划好的 skill 链。"""

        context = SkillContext(query=query, route=route)
        results = [self._registry.get(name).run(context) for name in plan_skill_names(route)]
        if not results:
            return AnswerMaterial(answer_points=["我可以继续帮你定位课程、环境或报错问题。"])
        return _merge_results(results)


def _merge_results(results: list[SkillResult]) -> AnswerMaterial:
    answer_points: list[str] = []
    citations = []
    diagnosis = None
    ticket_draft = None
    suggest_handoff = False
    for result in results:
        answer_points.extend(result.answer_points)
        citations.extend(result.citations)
        if result.diagnosis is not None:
            diagnosis = result.diagnosis
        if result.ticket_draft is not None:
            ticket_draft = result.ticket_draft
        suggest_handoff = suggest_handoff or result.suggest_handoff
    if not answer_points:
        answer_points.append("未检索到足够素材，建议转人工继续处理。")
        suggest_handoff = True
    return AnswerMaterial(
        answer_points=answer_points,
        citations=citations,
        diagnosis=diagnosis,
        ticket_draft=ticket_draft,
        suggest_handoff=suggest_handoff,
    )
