from __future__ import annotations

from datetime import datetime
from pathlib import Path

import pytest

from support_copilot.adapters.github import FakeGitHubClient
from support_copilot.ingestion import (
    clean_text,
    extract_chapter_label,
    ingest_sources,
    load_cache,
    load_documents,
    normalize_issue,
    save_cache,
)
from support_copilot.models import IngestionResult


def test_extract_chapter_label_handles_chinese_and_english() -> None:
    assert extract_chapter_label("章节 2.3 Agent 工具调用") == "章节2.3"
    assert extract_chapter_label("See Chapter 10.2 setup") == "章节10.2"
    assert extract_chapter_label("没有章节信息") is None


def test_clean_text_compacts_spaces_and_blank_lines() -> None:
    assert clean_text("  hello \t world \n\n  next  ") == "hello world\nnext"


def test_load_documents_reads_markdown_with_stable_ids(tmp_path: Path) -> None:
    docs_dir = tmp_path / "repo" / "docs"
    docs_dir.mkdir(parents=True)
    (docs_dir / "01 Intro.md").write_text("# 章节 1\n\n  内容  ", encoding="utf-8")
    (docs_dir / "ignore.txt").write_text("skip", encoding="utf-8")

    documents = load_documents(tmp_path / "repo")

    assert len(documents) == 1
    assert documents[0].doc_id == "docs-01-intro.md"
    assert documents[0].chapter_path == "docs/01 Intro.md"
    assert documents[0].text == "# 章节 1\n内容"


def test_load_documents_rejects_missing_repo(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        load_documents(tmp_path / "missing")


def test_normalize_issue_extracts_fields_and_resolution() -> None:
    raw = {
        "number": 7,
        "title": "章节 3.1 安装失败",
        "body": "  pip install 报错\n\n已解决：升级 Python  ",
        "state": "closed",
        "created_at": "2025-01-02T03:04:05Z",
        "labels": [{"name": "bug"}],
    }

    issue = normalize_issue(raw)

    assert issue.issue_id == "7"
    assert issue.chapter_label == "章节3.1"
    assert issue.resolution == "resolved"
    assert issue.created_at == datetime.fromisoformat("2025-01-02T03:04:05+00:00")


def test_normalize_issue_requires_valid_core_fields() -> None:
    with pytest.raises(ValueError):
        normalize_issue({"title": "", "state": "open", "created_at": "2025-01-01T00:00:00Z"})


def test_ingest_sources_uses_fake_github_and_writes_cache(tmp_path: Path) -> None:
    repo_path = tmp_path / "repo"
    repo_path.mkdir()
    (repo_path / "README.md").write_text("# 章节 1\nhello agents", encoding="utf-8")
    client = FakeGitHubClient(
        [
            {
                "number": 3,
                "title": "章节 1 问题",
                "body": "怎么运行？",
                "state": "open",
                "created_at": "2025-01-01T00:00:00Z",
            }
        ]
    )

    result = ingest_sources(repo_path, "owner/repo", client, tmp_path / "cache")

    assert len(result.documents) == 1
    assert len(result.issues) == 1
    assert load_cache(tmp_path / "cache") == result


def test_save_and_load_cache_roundtrip(tmp_path: Path) -> None:
    result = IngestionResult(documents=[], issues=[])

    path = save_cache(result, tmp_path)

    assert path.exists()
    assert load_cache(tmp_path) == result
