from __future__ import annotations

from dataclasses import dataclass

from support_copilot.knowledge import tokenize_for_search
from support_copilot.models import Citation, Issue
from support_copilot.orchestrator.registry import SkillContext, SkillResult


def issue_matches(query: str, issue: Issue) -> bool:
    """用轻量 token overlap 判断历史 issue 是否相关。"""

    query_tokens = set(tokenize_for_search(query))
    issue_tokens = set(tokenize_for_search(f"{issue.title}\n{issue.body}"))
    return bool(query_tokens & issue_tokens)


@dataclass(frozen=True)
class LookupIssueSkill:
    issues: list[Issue]
    limit: int = 3

    @property
    def name(self) -> str:
        return "lookup_issue"

    def run(self, context: SkillContext) -> SkillResult:
        matches = [issue for issue in self.issues if issue_matches(context.query, issue)][
            : self.limit
        ]
        citations = [
            Citation(
                source=f"issue:{issue.issue_id}",
                snippet=f"{issue.title}\n{issue.body}",
                score=1.0,
            )
            for issue in matches
        ]
        answer_points = [f"历史工单 {issue.issue_id} 提到：{issue.title}" for issue in matches]
        return SkillResult(answer_points=answer_points, citations=citations)
