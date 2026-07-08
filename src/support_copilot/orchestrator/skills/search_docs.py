from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from support_copilot.models import Citation, SearchResult
from support_copilot.orchestrator.registry import SkillContext, SkillResult


class Retriever(Protocol):
    """M2 检索契约。"""

    def query(self, query: str, k: int = 3) -> list[SearchResult]:
        """返回检索结果。"""


@dataclass(frozen=True)
class SearchDocsSkill:
    retriever: Retriever
    k: int = 3

    @property
    def name(self) -> str:
        return "search_docs"

    def run(self, context: SkillContext) -> SkillResult:
        results = self.retriever.query(context.query, k=self.k)
        citations = [
            Citation(source=result.chapter_path, snippet=result.chunk, score=result.score)
            for result in results
        ]
        answer_points = [
            f"参考 {result.chapter_path}：{result.chunk}"
            for result in results
            if result.score > 0.0
        ]
        return SkillResult(
            answer_points=answer_points,
            citations=citations,
            suggest_handoff=not citations,
        )
