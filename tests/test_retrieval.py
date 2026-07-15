from datetime import UTC, datetime

from healthcare_evidence_agent.models import EvidenceRecord
from healthcare_evidence_agent.retrieval import (
    EvaluationCase,
    HashEmbedding,
    LocalVectorStore,
    evaluate_retrieval,
)


def _record(record_id: str, title: str, text: str) -> EvidenceRecord:
    return EvidenceRecord(
        id=record_id,
        resource_type="DocumentReference",
        title=title,
        text=text,
        source_url=f"https://example.test/{record_id}",
        updated_at=datetime(2026, 7, 1, tzinfo=UTC),
    )


def test_semantic_retrieval_ranks_relevant_evidence_first() -> None:
    store = LocalVectorStore(HashEmbedding(dimensions=128))
    diabetes = _record(
        "doc-diabetes",
        "Diabetes screening",
        "A1C screening identifies elevated blood glucose and diabetes risk.",
    )
    cardiac = _record(
        "doc-cardiac", "Cardiac imaging", "Echocardiography evaluates heart structure and function."
    )
    store.upsert([cardiac, diabetes])

    results = store.search("blood glucose A1C screening", top_k=2)

    assert results[0].record.id == "doc-diabetes"
    assert results[0].score > results[1].score


def test_upsert_replaces_existing_record_without_duplication() -> None:
    store = LocalVectorStore(HashEmbedding())
    first = _record("doc-1", "First", "old content")
    updated = _record("doc-1", "First", "new content")

    store.upsert([first])
    store.upsert([updated])

    assert store.count == 1
    assert store.search("new content", top_k=1)[0].record.text == "new content"


def test_evaluation_reports_hit_rate_and_reciprocal_rank() -> None:
    store = LocalVectorStore(HashEmbedding(dimensions=128))
    store.upsert(
        [
            _record("doc-diabetes", "Diabetes screening", "A1C blood glucose screening"),
            _record("doc-cardiac", "Cardiac imaging", "echocardiography heart imaging"),
        ]
    )

    metrics = evaluate_retrieval(
        store,
        [
            EvaluationCase("A1C glucose", "doc-diabetes"),
            EvaluationCase("heart imaging", "doc-cardiac"),
        ],
        top_k=2,
    )

    assert metrics.hit_rate == 1.0
    assert metrics.mean_reciprocal_rank == 1.0
