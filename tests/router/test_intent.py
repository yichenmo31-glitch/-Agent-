from __future__ import annotations

import pytest

from support_copilot.adapters.llm import FakeLLMClient
from support_copilot.config import RouterConfig
from support_copilot.models import Intent
from support_copilot.router import build_route_prompt, parse_route_response, route_query


def test_build_route_prompt_contains_query_context_and_schema() -> None:
    prompt = build_route_prompt("怎么安装？", context="章节 1")

    assert "怎么安装？" in prompt
    assert "章节 1" in prompt
    assert "intent, chapter, confidence" in prompt


def test_parse_route_response_maps_chinese_intent() -> None:
    decision = parse_route_response(
        '{"intent":"环境配置排障","chapter":"章节1.2","confidence":0.88}'
    )

    assert decision.intent is Intent.ENV_TROUBLESHOOTING
    assert decision.chapter == "章节1.2"
    assert decision.confidence == 0.88
    assert decision.need_handoff_check is False


def test_parse_route_response_maps_english_intent_and_low_confidence() -> None:
    decision = parse_route_response(
        '{"intent":"course_qa","chapter":null,"confidence":0.2}',
        RouterConfig(confidence_threshold=0.5),
    )

    assert decision.intent is Intent.COURSE_QA
    assert decision.chapter is None
    assert decision.need_handoff_check is True


def test_parse_route_response_clamps_confidence() -> None:
    high = parse_route_response('{"intent":"闲聊兜底","chapter":null,"confidence":3}')
    low = parse_route_response('{"intent":"闲聊兜底","chapter":null,"confidence":-1}')

    assert high.confidence == 1.0
    assert low.confidence == 0.0


def test_parse_route_response_rejects_invalid_payload() -> None:
    with pytest.raises(ValueError):
        parse_route_response("not json")
    with pytest.raises(ValueError):
        parse_route_response('{"intent":"未知","chapter":null,"confidence":0.8}')
    with pytest.raises(ValueError):
        parse_route_response('{"intent":"课程内容答疑","chapter":false,"confidence":0.8}')


def test_route_query_uses_fake_llm_response() -> None:
    llm = FakeLLMClient(
        responses={"安装": '{"intent":"环境配置排障","chapter":"章节1","confidence":0.77}'}
    )

    decision = route_query("安装失败", llm)

    assert decision.intent is Intent.ENV_TROUBLESHOOTING
    assert decision.chapter == "章节1"
