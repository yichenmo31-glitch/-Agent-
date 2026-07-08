from __future__ import annotations

import hashlib
from dataclasses import dataclass
from typing import Protocol


class Embedder(Protocol):
    """文本向量化契约。"""

    def embed(self, texts: list[str]) -> list[list[float]]:
        """返回与 texts 等长的向量列表。"""


@dataclass(frozen=True)
class FakeEmbedder:
    """确定性 fake embedder，便于离线测试。"""

    dimensions: int = 8

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [self._embed_one(text) for text in texts]

    def _embed_one(self, text: str) -> list[float]:
        digest = hashlib.sha256(text.encode("utf-8")).digest()
        values = [float(digest[index] / 255.0) for index in range(self.dimensions)]
        norm = sum(value * value for value in values) ** 0.5
        if norm == 0.0:
            return values
        return [value / norm for value in values]
