from __future__ import annotations

import json
from typing import Any

from support_copilot.adapters.llm import LLMClient
from support_copilot.config import RouterConfig
from support_copilot.models import Intent, RouteDecision

_INTENT_ALIASES: dict[str, Intent] = {
    "课程内容答疑": Intent.COURSE_QA,
    "course_qa": Intent.COURSE_QA,
    "环境配置排障": Intent.ENV_TROUBLESHOOTING,
    "env_troubleshooting": Intent.ENV_TROUBLESHOOTING,
    "代码报错诊断": Intent.CODE_ERROR_DIAGNOSIS,
    "code_error_diagnosis": Intent.CODE_ERROR_DIAGNOSIS,
    "内容纠错": Intent.CONTENT_CORRECTION,
    "content_correction": Intent.CONTENT_CORRECTION,
    "闲聊兜底": Intent.CHITCHAT_FALLBACK,
    "chitchat_fallback": Intent.CHITCHAT_FALLBACK,
}


def build_route_prompt(query: str, context: str | None = None) -> str:
    """构造少样本分类 prompt。"""

    context_block = f"\n上下文：{context}" if context else ""
    intents = "课程内容答疑/环境配置排障/代码报错诊断/内容纠错/闲聊兜底"
    return (
        "你是智能客服意图分类器。"
        f"只能从这些意图中选择：{intents}。"
        "返回 JSON，字段为 intent, chapter, confidence。"
        "\n示例：Python 版本装不上 -> "
        '{"intent":"环境配置排障","chapter":"章节1","confidence":0.82}'
        "\n示例：这段代码报 ModuleNotFoundError -> "
        '{"intent":"代码报错诊断","chapter":null,"confidence":0.9}'
        f"{context_block}\n用户问题：{query}"
    )


def parse_route_response(response: str, config: RouterConfig | None = None) -> RouteDecision:
    """解析 LLM 分类 JSON。"""

    router_config = config or RouterConfig()
    payload = _extract_json_object(response)
    intent = _parse_intent(_required_string(payload, "intent"))
    chapter = _optional_string(payload, "chapter")
    confidence = _clamp_float(_required_number(payload, "confidence"))
    return RouteDecision(
        intent=intent,
        chapter=chapter,
        confidence=confidence,
        need_handoff_check=confidence < router_config.confidence_threshold,
    )


def route_query(
    query: str,
    llm_client: LLMClient,
    config: RouterConfig | None = None,
    context: str | None = None,
) -> RouteDecision:
    """调用 LLM 完成意图识别与路由。"""

    prompt = build_route_prompt(query, context=context)
    response = llm_client.complete(prompt)
    return parse_route_response(response, config=config)


def _extract_json_object(response: str) -> dict[str, Any]:
    start = response.find("{")
    end = response.rfind("}")
    if start < 0 or end < start:
        raise ValueError("LLM route response must contain JSON object")
    raw = json.loads(response[start : end + 1])
    if not isinstance(raw, dict):
        raise ValueError("LLM route JSON must be an object")
    return raw


def _parse_intent(value: str) -> Intent:
    intent = _INTENT_ALIASES.get(value)
    if intent is None:
        raise ValueError(f"unknown intent: {value}")
    return intent


def _required_string(payload: dict[str, Any], key: str) -> str:
    value = payload.get(key)
    if not isinstance(value, str) or not value:
        raise ValueError(f"{key} must be non-empty string")
    return value


def _optional_string(payload: dict[str, Any], key: str) -> str | None:
    value = payload.get(key)
    if value is None:
        return None
    if isinstance(value, str) and value:
        return value
    raise ValueError(f"{key} must be string or null")


def _required_number(payload: dict[str, Any], key: str) -> float:
    value = payload.get(key)
    if isinstance(value, int | float):
        return float(value)
    raise ValueError(f"{key} must be number")


def _clamp_float(value: float) -> float:
    return max(0.0, min(1.0, value))
