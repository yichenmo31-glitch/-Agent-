from __future__ import annotations

from typing import Protocol

from pydantic import BaseModel, Field

from support_copilot.models import Citation, Diagnosis, RouteDecision, TicketDraft


class SkillContext(BaseModel):
    """Skill 统一入参。"""

    query: str
    route: RouteDecision


class SkillResult(BaseModel):
    """Skill 统一出参，允许只填相关字段。"""

    answer_points: list[str] = Field(default_factory=list)
    citations: list[Citation] = Field(default_factory=list)
    diagnosis: Diagnosis | None = None
    suggest_handoff: bool = False
    ticket_draft: TicketDraft | None = None


class Skill(Protocol):
    """Skill 执行契约。"""

    @property
    def name(self) -> str:
        """注册名。"""

    def run(self, context: SkillContext) -> SkillResult:
        """执行 skill。"""


class SkillRegistry:
    """Skill 注册表。"""

    def __init__(self) -> None:
        self._skills: dict[str, Skill] = {}

    def register(self, skill: Skill) -> None:
        """注册或覆盖 skill。"""

        self._skills[skill.name] = skill

    def get(self, name: str) -> Skill:
        """按名称获取 skill。"""

        try:
            return self._skills[name]
        except KeyError as exc:
            raise KeyError(f"skill not registered: {name}") from exc

    def names(self) -> list[str]:
        """返回注册名。"""

        return sorted(self._skills)
