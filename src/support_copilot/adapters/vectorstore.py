from __future__ import annotations

from dataclasses import dataclass, field
from math import sqrt
from typing import Protocol


class VectorStore(Protocol):
    """向量库契约。"""

    def upsert(
        self,
        ids: list[str],
        vectors: list[list[float]],
        metadatas: list[dict[str, str]],
    ) -> None:
        """写入或更新向量。"""

    def query(self, vector: list[float], k: int) -> list[tuple[str, float, dict[str, str]]]:
        """返回 id、相似度、metadata。"""


@dataclass
class InMemoryVectorStore:
    """离线内存向量库。"""

    _items: dict[str, tuple[list[float], dict[str, str]]] = field(default_factory=dict)

    def upsert(
        self,
        ids: list[str],
        vectors: list[list[float]],
        metadatas: list[dict[str, str]],
    ) -> None:
        if not (len(ids) == len(vectors) == len(metadatas)):
            raise ValueError("ids, vectors and metadatas must have same length")
        for item_id, vector, metadata in zip(ids, vectors, metadatas, strict=True):
            self._items[item_id] = (list(vector), dict(metadata))

    def query(self, vector: list[float], k: int) -> list[tuple[str, float, dict[str, str]]]:
        scored = [
            (item_id, _cosine(vector, stored_vector), dict(metadata))
            for item_id, (stored_vector, metadata) in self._items.items()
        ]
        scored.sort(key=lambda item: item[1], reverse=True)
        return scored[:k]


def _cosine(left: list[float], right: list[float]) -> float:
    if len(left) != len(right):
        raise ValueError("vectors must have same dimension")
    denominator = sqrt(sum(value * value for value in left)) * sqrt(
        sum(value * value for value in right)
    )
    if denominator == 0.0:
        return 0.0
    return sum(a * b for a, b in zip(left, right, strict=True)) / denominator
