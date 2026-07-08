from __future__ import annotations

import json
import re
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from support_copilot.adapters.github import GitHubClient
from support_copilot.models import Document, IngestionResult, Issue

_CHAPTER_PATTERN = re.compile(r"(章节\s*\d+(?:\.\d+)*|\bchapter\s*\d+(?:\.\d+)*)", re.IGNORECASE)
_WHITESPACE_PATTERN = re.compile(r"[ \t\r\f\v]+")


def extract_chapter_label(text: str) -> str | None:
    """从标题或正文中抽取章节标签。"""

    match = _CHAPTER_PATTERN.search(text)
    if match is None:
        return None
    return re.sub(r"\s+", "", match.group(1)).lower().replace("chapter", "章节")


def clean_text(text: str) -> str:
    """归一化文本空白，保留段落换行。"""

    normalized_lines = [_WHITESPACE_PATTERN.sub(" ", line).strip() for line in text.splitlines()]
    compact_lines = [line for line in normalized_lines if line]
    return "\n".join(compact_lines)


def load_documents(repo_path: Path) -> list[Document]:
    """递归读取 markdown 文档。"""

    if not repo_path.exists():
        raise FileNotFoundError(f"repo path not found: {repo_path}")
    documents: list[Document] = []
    for path in sorted(repo_path.rglob("*.md")):
        if ".git" in path.parts:
            continue
        text = clean_text(path.read_text(encoding="utf-8"))
        if not text:
            continue
        chapter_path = path.relative_to(repo_path).as_posix()
        documents.append(
            Document(
                doc_id=_stable_doc_id(chapter_path),
                chapter_path=chapter_path,
                text=text,
            )
        )
    return documents


def normalize_issue(raw_issue: dict[str, Any]) -> Issue:
    """将 GitHub issue JSON 清洗成稳定模型。"""

    title = clean_text(_string_field(raw_issue, "title"))
    body = clean_text(_optional_string_field(raw_issue, "body") or "")
    resolution = _extract_resolution(raw_issue, body)
    created_at = _parse_datetime(_string_field(raw_issue, "created_at"))
    issue_id = str(_int_or_string_field(raw_issue, "number", fallback_key="id"))
    return Issue(
        issue_id=issue_id,
        title=title,
        body=body,
        chapter_label=extract_chapter_label(f"{title}\n{body}"),
        state=_string_field(raw_issue, "state"),
        resolution=resolution,
        created_at=created_at,
    )


def ingest_sources(
    repo_path: Path,
    repo_id: str,
    github_client: GitHubClient,
    cache_dir: Path,
    since: str | None = None,
) -> IngestionResult:
    """读取本地文档与 GitHub issues，并写入缓存。"""

    documents = load_documents(repo_path)
    issues = [normalize_issue(issue) for issue in github_client.list_issues(repo_id, since=since)]
    result = IngestionResult(documents=documents, issues=issues)
    save_cache(result, cache_dir)
    return result


def save_cache(result: IngestionResult, cache_dir: Path) -> Path:
    """保存接入结果缓存。"""

    cache_dir.mkdir(parents=True, exist_ok=True)
    cache_path = cache_dir / "ingestion_cache.json"
    cache_path.write_text(result.model_dump_json(indent=2), encoding="utf-8")
    return cache_path


def load_cache(cache_dir: Path) -> IngestionResult:
    """读取接入结果缓存。"""

    cache_path = cache_dir / "ingestion_cache.json"
    payload = json.loads(cache_path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError("cache payload must be an object")
    return IngestionResult.model_validate(payload)


def _stable_doc_id(chapter_path: str) -> str:
    return re.sub(r"[^a-zA-Z0-9_.-]+", "-", chapter_path).strip("-").lower()


def _string_field(raw: dict[str, Any], key: str) -> str:
    value = raw.get(key)
    if isinstance(value, str) and value:
        return value
    raise ValueError(f"issue field {key!r} must be non-empty string")


def _optional_string_field(raw: dict[str, Any], key: str) -> str | None:
    value = raw.get(key)
    if value is None:
        return None
    if isinstance(value, str):
        return value
    raise ValueError(f"issue field {key!r} must be string or null")


def _int_or_string_field(raw: dict[str, Any], key: str, fallback_key: str) -> int | str:
    value = raw.get(key, raw.get(fallback_key))
    if isinstance(value, int | str):
        return value
    raise ValueError(f"issue field {key!r} or {fallback_key!r} must exist")


def _parse_datetime(value: str) -> datetime:
    normalized = value.replace("Z", "+00:00")
    parsed = datetime.fromisoformat(normalized)
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=UTC)
    return parsed


def _extract_resolution(raw_issue: dict[str, Any], body: str) -> str | None:
    labels = raw_issue.get("labels", [])
    if isinstance(labels, list):
        label_names = [_label_name(label) for label in labels]
        if any(name in {"resolved", "fixed", "已解决"} for name in label_names):
            return "resolved"
    lowered = body.lower()
    if "fixed by" in lowered or "解决" in body:
        return "resolved"
    return None


def _label_name(label: object) -> str:
    if isinstance(label, dict):
        name = label.get("name")
        return str(name).lower() if name is not None else ""
    return str(label).lower()
