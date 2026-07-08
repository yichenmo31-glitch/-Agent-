from __future__ import annotations

from dataclasses import dataclass

from support_copilot.models import TicketDraft
from support_copilot.orchestrator.registry import SkillContext, SkillResult


@dataclass(frozen=True)
class DraftTicketSkill:
    @property
    def name(self) -> str:
        return "draft_ticket"

    def run(self, context: SkillContext) -> SkillResult:
        chapter = context.route.chapter or "未定位章节"
        draft = TicketDraft(
            title=f"[{chapter}] 用户反馈待核查",
            body=context.query,
            labels=["needs-human-review", context.route.intent.value],
            metadata={"chapter": chapter},
        )
        return SkillResult(
            answer_points=["已生成工单草稿，等待人工确认后再提交。"],
            suggest_handoff=True,
            ticket_draft=draft,
        )
