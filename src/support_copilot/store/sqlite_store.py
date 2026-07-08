from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from types import TracebackType

from support_copilot.models import ConversationRecord, Intent


def serialize_record(record: ConversationRecord) -> str:
    """序列化会话记录。"""

    return record.model_dump_json()


def deserialize_record(payload: str) -> ConversationRecord:
    """反序列化会话记录。"""

    raw = json.loads(payload)
    if not isinstance(raw, dict):
        raise ValueError("conversation payload must be an object")
    return ConversationRecord.model_validate(raw)


class ConversationStore:
    """SQLite 会话仓库。"""

    def __init__(self, db_path: Path) -> None:
        self._connection = sqlite3.connect(db_path)
        self._connection.row_factory = sqlite3.Row

    def initialize(self) -> None:
        """初始化只增 schema。"""

        self._connection.execute(
            """
            CREATE TABLE IF NOT EXISTS conversations (
                conversation_id TEXT NOT NULL,
                turn_id TEXT NOT NULL PRIMARY KEY,
                user_query TEXT NOT NULL,
                intent TEXT NOT NULL,
                handoff INTEGER NOT NULL,
                created_at TEXT NOT NULL,
                payload_json TEXT NOT NULL
            )
            """
        )
        self._connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_conversations_conversation_id "
            "ON conversations(conversation_id)"
        )
        self._connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_conversations_intent ON conversations(intent)"
        )
        self._connection.commit()

    def add_record(self, record: ConversationRecord) -> None:
        """写入一条完整会话记录。"""

        self._connection.execute(
            """
            INSERT INTO conversations (
                conversation_id,
                turn_id,
                user_query,
                intent,
                handoff,
                created_at,
                payload_json
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                record.conversation_id,
                record.turn_id,
                record.user_query,
                record.route.intent.value,
                1 if record.response.handoff else 0,
                record.created_at.isoformat(),
                serialize_record(record),
            ),
        )
        self._connection.commit()

    def query_records(
        self,
        *,
        conversation_id: str | None = None,
        intent: Intent | None = None,
        handoff: bool | None = None,
        limit: int | None = None,
    ) -> list[ConversationRecord]:
        """按条件查询会话记录。"""

        clauses: list[str] = []
        params: list[str | int] = []
        if conversation_id is not None:
            clauses.append("conversation_id = ?")
            params.append(conversation_id)
        if intent is not None:
            clauses.append("intent = ?")
            params.append(intent.value)
        if handoff is not None:
            clauses.append("handoff = ?")
            params.append(1 if handoff else 0)
        sql = "SELECT payload_json FROM conversations"
        if clauses:
            sql += " WHERE " + " AND ".join(clauses)
        sql += " ORDER BY created_at ASC"
        if limit is not None:
            if limit <= 0:
                raise ValueError("limit must be positive")
            sql += " LIMIT ?"
            params.append(limit)
        cursor = self._connection.execute(sql, params)
        return [deserialize_record(str(row["payload_json"])) for row in cursor.fetchall()]

    def close(self) -> None:
        """关闭数据库连接。"""

        self._connection.close()

    def __enter__(self) -> ConversationStore:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        _ = (exc_type, exc_value, traceback)
        self.close()
