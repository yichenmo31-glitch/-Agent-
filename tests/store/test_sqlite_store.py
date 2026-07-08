from __future__ import annotations

import sqlite3
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from support_copilot.models import (
    AnswerMaterial,
    Citation,
    ConfidenceBundle,
    ConversationRecord,
    FinalResponse,
    Intent,
    ResponseInput,
    RouteDecision,
)
from support_copilot.responder import synthesize_response
from support_copilot.store import ConversationStore, deserialize_record, serialize_record


def make_record(
    turn_id: str,
    *,
    conversation_id: str = "c1",
    intent: Intent = Intent.COURSE_QA,
    handoff: bool = False,
    created_at: datetime | None = None,
) -> ConversationRecord:
    route = RouteDecision(intent=intent, confidence=0.9)
    material = AnswerMaterial(
        answer_points=["answer"],
        citations=[Citation(source="docs/a.md", snippet="answer")],
    )
    response = FinalResponse(
        final_answer="answer",
        citations=material.citations,
        handoff=handoff,
    )
    return ConversationRecord(
        conversation_id=conversation_id,
        turn_id=turn_id,
        user_query="question",
        route=route,
        material=material,
        response=response,
        created_at=created_at or datetime(2025, 1, 1, tzinfo=UTC),
    )


def test_serialize_and_deserialize_record_roundtrip() -> None:
    record = make_record("t1")

    payload = serialize_record(record)

    assert deserialize_record(payload) == record


def test_deserialize_record_rejects_non_object() -> None:
    with pytest.raises(ValueError):
        deserialize_record("[]")


def test_conversation_store_writes_and_queries_records(tmp_path: Path) -> None:
    store = ConversationStore(tmp_path / "session.db")
    store.initialize()
    first = make_record("t1", created_at=datetime(2025, 1, 1, tzinfo=UTC))
    second = make_record(
        "t2",
        conversation_id="c2",
        intent=Intent.CODE_ERROR_DIAGNOSIS,
        handoff=True,
        created_at=datetime(2025, 1, 1, tzinfo=UTC) + timedelta(seconds=1),
    )

    store.add_record(first)
    store.add_record(second)

    assert store.query_records(conversation_id="c1") == [first]
    assert store.query_records(intent=Intent.CODE_ERROR_DIAGNOSIS) == [second]
    assert store.query_records(handoff=True) == [second]
    assert store.query_records(limit=1) == [first]
    store.close()


def test_conversation_store_rejects_duplicate_turn_id(tmp_path: Path) -> None:
    with ConversationStore(tmp_path / "session.db") as store:
        store.initialize()
        record = make_record("t1")
        store.add_record(record)

        with pytest.raises(sqlite3.IntegrityError):
            store.add_record(record)


def test_conversation_store_rejects_invalid_limit(tmp_path: Path) -> None:
    with ConversationStore(tmp_path / "session.db") as store:
        store.initialize()

        with pytest.raises(ValueError):
            store.query_records(limit=0)


def test_store_accepts_response_from_m5_contract(tmp_path: Path) -> None:
    response = synthesize_response(
        ResponseInput(
            answer_points=["参考资料"],
            citations=[Citation(source="docs/a.md", snippet="参考资料")],
            confidences=ConfidenceBundle(
                route_confidence=0.9,
                retrieval_confidence=0.9,
                generation_confidence=0.9,
            ),
        )
    )
    record = make_record("t1")
    record.response = response
    with ConversationStore(tmp_path / "session.db") as store:
        store.initialize()
        store.add_record(record)

        assert store.query_records()[0].response == response
