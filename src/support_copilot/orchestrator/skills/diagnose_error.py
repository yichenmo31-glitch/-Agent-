from __future__ import annotations

from dataclasses import dataclass

from support_copilot.models import Diagnosis
from support_copilot.orchestrator.registry import SkillContext, SkillResult


def classify_error(text: str) -> str:
    """粗粒度报错根因分类。"""

    lowered = text.lower()
    if "modulenotfounderror" in lowered or "no module named" in lowered:
        return "environment"
    if "version" in lowered or "版本" in text:
        return "version"
    if "typeerror" in lowered or "valueerror" in lowered or "参数" in text:
        return "parameter"
    if "traceback" in lowered or "error" in lowered or "报错" in text:
        return "code"
    return "unknown"


@dataclass(frozen=True)
class DiagnoseErrorSkill:
    @property
    def name(self) -> str:
        return "diagnose_error"

    def run(self, context: SkillContext) -> SkillResult:
        root_cause = classify_error(context.query)
        suggestions = _suggestions(root_cause)
        diagnosis = Diagnosis(
            root_cause=root_cause,
            related_chapter=context.route.chapter,
            fix_suggestions=suggestions,
        )
        return SkillResult(
            answer_points=[f"初步判断根因类型为 {root_cause}。", *suggestions],
            diagnosis=diagnosis,
            suggest_handoff=root_cause == "unknown",
        )


def _suggestions(root_cause: str) -> list[str]:
    mapping: dict[str, list[str]] = {
        "environment": ["检查依赖是否安装在当前 Python 环境中。", "确认虚拟环境已激活。"],
        "version": ["对照课程要求检查 Python 与核心库版本。"],
        "parameter": ["核对函数入参与示例代码是否一致。"],
        "code": ["保留完整 traceback，并从最底部异常开始定位。"],
        "unknown": ["补充完整报错、运行命令、系统与 Python 版本。"],
    }
    return mapping[root_cause]
