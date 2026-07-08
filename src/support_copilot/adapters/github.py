from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol

import requests


class GitHubClient(Protocol):
    """GitHub issue 读取契约。"""

    def list_issues(self, repo_id: str, since: str | None = None) -> list[dict[str, Any]]:
        """返回原始 issue JSON。"""


@dataclass(frozen=True)
class FakeGitHubClient:
    """测试用 GitHub fake。"""

    issues: list[dict[str, Any]]

    def list_issues(self, repo_id: str, since: str | None = None) -> list[dict[str, Any]]:
        _ = (repo_id, since)
        return [dict(issue) for issue in self.issues]


@dataclass(frozen=True)
class RequestsGitHubClient:
    """真实 GitHub 客户端；测试不使用。"""

    token: str | None = None
    base_url: str = "https://api.github.com"
    timeout_seconds: float = 20.0

    def list_issues(self, repo_id: str, since: str | None = None) -> list[dict[str, Any]]:
        headers = {"Accept": "application/vnd.github+json"}
        if self.token is not None:
            headers["Authorization"] = f"Bearer {self.token}"
        params: dict[str, str] = {"state": "all", "per_page": "100"}
        if since is not None:
            params["since"] = since
        response = requests.get(
            f"{self.base_url}/repos/{repo_id}/issues",
            headers=headers,
            params=params,
            timeout=self.timeout_seconds,
        )
        response.raise_for_status()
        raw = response.json()
        if not isinstance(raw, list):
            raise ValueError("GitHub issues response must be a list")
        return [item for item in raw if isinstance(item, dict)]
