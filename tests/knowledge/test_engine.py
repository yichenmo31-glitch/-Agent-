from __future__ import annotations

from dataclasses import dataclass

import pytest

from support_copilot.adapters.vectorstore import InMemoryVectorStore
from support_copilot.config import KnowledgeConfig
from support_copilot.knowledge import HybridKnowledgeBase, chunk_document, tokenize_for_search
from support_copilot.models import Document


@dataclass(frozen=True)
class KeywordEmbedder:
    keyword: str

    def embed(self, texts: list[str]) -> list[list[float]]:
        vectors: list[list[float]] = []
        for text in texts:
            vectors.append([1.0, 0.0] if self.keyword in text else [0.0, 1.0])
        return vectors


def test_tokenize_for_search_builds_cjk_bigrams_and_words() -> None:
    tokens = tokenize_for_search("安装 Python3 报错")

    assert "安装" in tokens
    assert "python3" in tokens
    assert "报错" in tokens


def test_chunk_document_splits_by_heading_and_windows() -> None:
    document = Document(
        doc_id="doc",
        chapter_path="docs/a.md",
        text="# 章节 1\n安装说明\n## 小节\n" + "环境" * 80,
    )

    chunks = chunk_document(document, chunk_size=60, chunk_overlap=10)

    assert len(chunks) > 2
    assert chunks[0].chapter_path == "docs/a.md"
    assert chunks[0].text.startswith("# 章节 1")


def test_chunk_document_rejects_invalid_overlap() -> None:
    document = Document(doc_id="doc", chapter_path="a.md", text="content")

    with pytest.raises(ValueError):
        chunk_document(document, chunk_size=10, chunk_overlap=10)


def test_hybrid_knowledge_base_returns_expected_source() -> None:
    kb = HybridKnowledgeBase(
        KeywordEmbedder("安装"),
        InMemoryVectorStore(),
        KnowledgeConfig(chunk_size=120, chunk_overlap=0),
    )
    documents = [
        Document(doc_id="install", chapter_path="docs/install.md", text="# 章节 1\n如何安装环境"),
        Document(doc_id="chat", chapter_path="docs/chat.md", text="# 章节 2\n闲聊能力介绍"),
    ]

    indexed = kb.add_documents(documents)
    results = kb.query("安装环境", k=1)

    assert indexed == 2
    assert results[0].doc_id == "install"
    assert results[0].chapter_path == "docs/install.md"
    assert results[0].score > 0.0


def test_hybrid_knowledge_base_handles_empty_index_and_bad_k() -> None:
    kb = HybridKnowledgeBase(KeywordEmbedder("x"), InMemoryVectorStore())

    assert kb.query("anything") == []
    with pytest.raises(ValueError):
        kb.query("anything", k=0)


def test_hybrid_knowledge_base_incrementally_updates_same_docs() -> None:
    kb = HybridKnowledgeBase(
        KeywordEmbedder("报错"),
        InMemoryVectorStore(),
        KnowledgeConfig(chunk_size=120, chunk_overlap=0),
    )
    document = Document(doc_id="err", chapter_path="docs/error.md", text="# 章节 3\n报错诊断")

    first = kb.add_documents([document])
    second = kb.add_documents([document])
    results = kb.query("报错", k=3)

    assert first == 1
    assert second == 1
    assert len(results) == 1
