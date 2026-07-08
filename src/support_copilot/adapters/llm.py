from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

import requests


class LLMClient(Protocol):
    """LLM 生成契约。"""

    def complete(self, prompt: str) -> str:
        """根据 prompt 返回文本。"""


@dataclass(frozen=True)
class FakeLLMClient:
    """按关键字或顺序返回固定内容的 fake LLM。"""

    responses: dict[str, str]
    default_response: str = ""

    def complete(self, prompt: str) -> str:
        for key, response in self.responses.items():
            if key in prompt:
                return response
        return self.default_response


@dataclass(frozen=True)
class DeepSeekLLMClient:
    """DeepSeek 兼容 OpenAI Chat Completions 的真实客户端；测试不使用。"""

    api_key: str
    model: str = "deepseek-chat"
    base_url: str = "https://api.deepseek.com/chat/completions"
    timeout_seconds: float = 30.0

    def complete(self, prompt: str) -> str:
        response = requests.post(
            self.base_url,
            headers={"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"},
            json={
                "model": self.model,
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0,
            },
            timeout=self.timeout_seconds,
        )
        response.raise_for_status()
        payload = response.json()
        content = payload["choices"][0]["message"]["content"]
        if not isinstance(content, str):
            raise ValueError("LLM response content must be string")
        return content
