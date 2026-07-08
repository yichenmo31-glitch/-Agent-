from __future__ import annotations

import math
import re
from dataclasses import dataclass
from hashlib import sha1
from itertools import pairwise

from support_copilot.adapters.embedding import Embedder
from support_copilot.adapters.vectorstore import VectorStore
from support_copilot.config import KnowledgeConfig
from support_copilot.models import Document, SearchResult

_WORD_PATTERN = re.compile(r"[a-zA-Z0-9_+-]+")
_CJK_PATTERN = re.compile(r"[\u4e00-\u9fff]")
_HEADING_PATTERN = re.compile(r"^(#{1,6})\s+(.+)$")


@dataclass(frozen=True)
class IndexedChunk:
    """知识库内部 chunk。"""

    chunk_id: str
    doc_id: str
    chapter_path: str
    text: str
    tokens: list[str]


def tokenize_for_search(text: str) -> list[str]:
    """中文 2-gram + 英文词的轻量 tokenizer。"""

    lowered = text.lower()
    tokens = _WORD_PATTERN.findall(lowered)
    cjk_chars = _CJK_PATTERN.findall(lowered)
    if len(cjk_chars) == 1:
        tokens.extend(cjk_chars)
    else:
        tokens.extend("".join(pair) for pair in pairwise(cjk_chars))
    return tokens


def chunk_document(
    document: Document,
    chunk_size: int = 420,
    chunk_overlap: int = 40,
) -> list[IndexedChunk]:
    """按 markdown 标题分块，长段落再按窗口切分。"""

    if chunk_overlap >= chunk_size:
        raise ValueError("chunk_overlap must be smaller than chunk_size")
    sections = _split_markdown_sections(document.text)
    chunks: list[IndexedChunk] = []
    for section_index, section in enumerate(sections):
        for window_index, window in enumerate(_window_text(section, chunk_size, chunk_overlap)):
            chunk_id = _chunk_id(document.doc_id, section_index, window_index, window)
            chunks.append(
                IndexedChunk(
                    chunk_id=chunk_id,
                    doc_id=document.doc_id,
                    chapter_path=document.chapter_path,
                    text=window,
                    tokens=tokenize_for_search(window),
                )
            )
    return chunks


class HybridKnowledgeBase:
    """BM25 + 向量相似度融合检索。"""

    def __init__(
        self,
        embedder: Embedder,
        vectorstore: VectorStore,
        config: KnowledgeConfig | None = None,
    ) -> None:
        self._embedder = embedder
        self._vectorstore = vectorstore
        self._config = config or KnowledgeConfig()
        self._chunks: dict[str, IndexedChunk] = {}

    def add_documents(self, documents: list[Document]) -> int:
        """增量索引文档，返回新增或更新的 chunk 数。"""

        chunks = [
            chunk
            for document in documents
            for chunk in chunk_document(
                document,
                self._config.chunk_size,
                self._config.chunk_overlap,
            )
        ]
        if not chunks:
            return 0
        vectors = self._embedder.embed([chunk.text for chunk in chunks])
        metadatas = [
            {
                "doc_id": chunk.doc_id,
                "chapter_path": chunk.chapter_path,
                "chunk": chunk.text,
            }
            for chunk in chunks
        ]
        self._vectorstore.upsert([chunk.chunk_id for chunk in chunks], vectors, metadatas)
        for chunk in chunks:
            self._chunks[chunk.chunk_id] = chunk
        return len(chunks)

    def query(self, query: str, k: int = 3) -> list[SearchResult]:
        """返回融合排序后的 top-k 结果。"""

        if k <= 0:
            raise ValueError("k must be positive")
        if not self._chunks:
            return []
        query_tokens = tokenize_for_search(query)
        bm25_scores = _bm25_scores(query_tokens, list(self._chunks.values()))
        query_vector = self._embedder.embed([query])[0]
        vector_hits = self._vectorstore.query(query_vector, max(k * 3, k))
        vector_scores = {chunk_id: score for chunk_id, score, _metadata in vector_hits}
        fused_scores = _fuse_scores(
            bm25_scores,
            vector_scores,
            self._config.bm25_weight,
            self._config.vector_weight,
        )
        ranked_ids = sorted(fused_scores, key=lambda chunk_id: fused_scores[chunk_id], reverse=True)
        results: list[SearchResult] = []
        for chunk_id in ranked_ids[:k]:
            chunk = self._chunks[chunk_id]
            results.append(
                SearchResult(
                    chunk=chunk.text,
                    chapter_path=chunk.chapter_path,
                    score=fused_scores[chunk_id],
                    doc_id=chunk.doc_id,
                )
            )
        return results


def _split_markdown_sections(text: str) -> list[str]:
    sections: list[list[str]] = []
    current: list[str] = []
    for line in text.splitlines():
        if _HEADING_PATTERN.match(line) and current:
            sections.append(current)
            current = [line]
        else:
            current.append(line)
    if current:
        sections.append(current)
    return ["\n".join(lines).strip() for lines in sections if "\n".join(lines).strip()]


def _window_text(text: str, chunk_size: int, overlap: int) -> list[str]:
    if len(text) <= chunk_size:
        return [text]
    windows: list[str] = []
    start = 0
    while start < len(text):
        end = min(start + chunk_size, len(text))
        windows.append(text[start:end].strip())
        if end == len(text):
            break
        start = end - overlap
    return [window for window in windows if window]


def _chunk_id(doc_id: str, section_index: int, window_index: int, text: str) -> str:
    digest = sha1(text.encode("utf-8")).hexdigest()[:10]
    return f"{doc_id}:{section_index}:{window_index}:{digest}"


def _bm25_scores(query_tokens: list[str], chunks: list[IndexedChunk]) -> dict[str, float]:
    if not query_tokens:
        return {chunk.chunk_id: 0.0 for chunk in chunks}
    document_frequency = _document_frequency(chunks)
    average_length = sum(len(chunk.tokens) for chunk in chunks) / max(len(chunks), 1)
    scores: dict[str, float] = {}
    for chunk in chunks:
        score = 0.0
        token_counts = _token_counts(chunk.tokens)
        for token in query_tokens:
            frequency = token_counts.get(token, 0)
            if frequency == 0:
                continue
            numerator = len(chunks) - document_frequency[token] + 0.5
            idf = math.log(numerator / (document_frequency[token] + 0.5) + 1)
            denominator = frequency + 1.5 * (
                1 - 0.75 + 0.75 * len(chunk.tokens) / max(average_length, 1.0)
            )
            score += idf * (frequency * 2.5) / denominator
        scores[chunk.chunk_id] = score
    return scores


def _document_frequency(chunks: list[IndexedChunk]) -> dict[str, int]:
    frequency: dict[str, int] = {}
    for chunk in chunks:
        for token in set(chunk.tokens):
            frequency[token] = frequency.get(token, 0) + 1
    return frequency


def _token_counts(tokens: list[str]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for token in tokens:
        counts[token] = counts.get(token, 0) + 1
    return counts


def _fuse_scores(
    bm25_scores: dict[str, float],
    vector_scores: dict[str, float],
    bm25_weight: float,
    vector_weight: float,
) -> dict[str, float]:
    all_ids = set(bm25_scores) | set(vector_scores)
    normalized_bm25 = _normalize({item_id: bm25_scores.get(item_id, 0.0) for item_id in all_ids})
    normalized_vector = _normalize(
        {item_id: vector_scores.get(item_id, 0.0) for item_id in all_ids}
    )
    return {
        item_id: bm25_weight * normalized_bm25[item_id] + vector_weight * normalized_vector[item_id]
        for item_id in all_ids
    }


def _normalize(scores: dict[str, float]) -> dict[str, float]:
    if not scores:
        return {}
    minimum = min(scores.values())
    maximum = max(scores.values())
    if math.isclose(minimum, maximum):
        return {item_id: 1.0 if score > 0.0 else 0.0 for item_id, score in scores.items()}
    return {item_id: (score - minimum) / (maximum - minimum) for item_id, score in scores.items()}
