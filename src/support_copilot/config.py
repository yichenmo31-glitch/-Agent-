from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field


class RouterConfig(BaseModel):
    """意图路由阈值。"""

    confidence_threshold: float = Field(default=0.65, ge=0.0, le=1.0)


class ResponderConfig(BaseModel):
    """转人工策略阈值。"""

    min_confidence: float = Field(default=0.55, ge=0.0, le=1.0)
    unresolved_turns: int = Field(default=3, ge=1)
    negative_sentiments: tuple[str, ...] = ("angry", "frustrated")
    high_risk_intents: tuple[str, ...] = ("content_correction",)


class KnowledgeConfig(BaseModel):
    """检索参数。"""

    chunk_size: int = Field(default=420, ge=80)
    chunk_overlap: int = Field(default=40, ge=0)
    vector_weight: float = Field(default=0.55, ge=0.0, le=1.0)
    bm25_weight: float = Field(default=0.45, ge=0.0, le=1.0)


class AppConfig(BaseModel):
    """应用配置。"""

    router: RouterConfig = Field(default_factory=RouterConfig)
    responder: ResponderConfig = Field(default_factory=ResponderConfig)
    knowledge: KnowledgeConfig = Field(default_factory=KnowledgeConfig)


def load_config(path: Path | None = None) -> AppConfig:
    """从 YAML 读取配置；不存在时返回默认配置。"""

    if path is None or not path.exists():
        return AppConfig()
    raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    if not isinstance(raw, dict):
        raise ValueError("配置文件必须是 YAML mapping")
    data: dict[str, Any] = raw
    return AppConfig.model_validate(data)
