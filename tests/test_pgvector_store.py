from datetime import UTC, datetime

from healthcare_evidence_agent.models import EvidenceRecord
from healthcare_evidence_agent.pgvector_store import PgVectorStore
from healthcare_evidence_agent.retrieval import HashEmbedding


class FakeCursor:
    def __init__(self, log: list[tuple[str, object]]) -> None:
        self.log = log
        self.last_sql = ""

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return None

    def execute(self, statement: str, params=None):
        self.last_sql = statement
        self.log.append((statement, params))
        return self

    def executemany(self, statement: str, params):
        rows = list(params)
        self.last_sql = statement
        self.log.append((statement, rows))
        return self

    def fetchone(self):
        return (1,)

    def fetchall(self):
        return [
            (
                "Observation/1",
                "Observation",
                "A1C",
                "A1C synthetic evidence",
                "https://example.test/fhir/Observation/1",
                datetime(2026, 7, 1, tzinfo=UTC),
                {"synthetic": True},
                0.91,
            )
        ]


class FakeConnection:
    def __init__(self, log: list[tuple[str, object]]) -> None:
        self.log = log

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return None

    def cursor(self):
        return FakeCursor(self.log)


def test_pgvector_store_uses_schema_and_parameterized_queries() -> None:
    log: list[tuple[str, object]] = []
    connector = lambda _: FakeConnection(log)  # noqa: E731
    store = PgVectorStore(
        "postgresql://local/test",
        HashEmbedding(dimensions=64),
        connector=connector,
        vector_registrar=lambda _: None,
    )
    record = EvidenceRecord(
        id="Observation/1",
        resource_type="Observation",
        title="A1C",
        text="A1C synthetic evidence",
        source_url="https://example.test/fhir/Observation/1",
        updated_at=datetime(2026, 7, 1, tzinfo=UTC),
        metadata={"synthetic": True},
    )

    store.initialize()
    store.upsert([record])
    results = store.search("A1C", top_k=1)

    assert store.count == 1
    assert results[0].record.id == "Observation/1"
    assert results[0].score == 0.91
    assert any("vector(64)" in statement for statement, _ in log)
    assert any("VALUES (%s" in statement and params for statement, params in log)
