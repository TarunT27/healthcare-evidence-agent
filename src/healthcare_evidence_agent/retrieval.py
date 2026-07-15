import hashlib
import math
import re
from dataclasses import dataclass
from typing import Protocol

from healthcare_evidence_agent.models import EvidenceRecord

_TOKEN_PATTERN = re.compile(r"[a-z0-9]+")


class EmbeddingModel(Protocol):
    dimensions: int

    def embed(self, text: str) -> list[float]: ...


class EvidenceStore(Protocol):
    @property
    def count(self) -> int: ...

    def upsert(self, records: list[EvidenceRecord]) -> None: ...

    def search(self, query: str, *, top_k: int) -> list["SearchResult"]: ...


class HashEmbedding:
    """Deterministic local embedding for a zero-key demo and reliable tests."""

    def __init__(self, dimensions: int = 256) -> None:
        if dimensions < 32:
            raise ValueError("Embedding dimensions must be at least 32")
        self.dimensions = dimensions

    def embed(self, text: str) -> list[float]:
        vector = [0.0] * self.dimensions
        for token in _TOKEN_PATTERN.findall(text.lower()):
            digest = hashlib.sha256(token.encode("utf-8")).digest()
            index = int.from_bytes(digest[:4], "big") % self.dimensions
            vector[index] += 1.0 if digest[4] % 2 == 0 else -1.0
        norm = math.sqrt(sum(value * value for value in vector))
        return [value / norm for value in vector] if norm else vector


@dataclass(frozen=True)
class SearchResult:
    record: EvidenceRecord
    score: float


@dataclass(frozen=True)
class EvaluationCase:
    query: str
    expected_record_id: str


@dataclass(frozen=True)
class EvaluationMetrics:
    hit_rate: float
    mean_reciprocal_rank: float
    cases: int


def _cosine(left: list[float], right: list[float]) -> float:
    return sum(a * b for a, b in zip(left, right, strict=True))


class LocalVectorStore:
    def __init__(self, embedding: EmbeddingModel) -> None:
        self.embedding = embedding
        self._records: dict[str, EvidenceRecord] = {}
        self._vectors: dict[str, list[float]] = {}

    @property
    def count(self) -> int:
        return len(self._records)

    def upsert(self, records: list[EvidenceRecord]) -> None:
        for record in records:
            self._records[record.id] = record
            self._vectors[record.id] = self.embedding.embed(f"{record.title} {record.text}")

    def search(self, query: str, *, top_k: int) -> list[SearchResult]:
        query_vector = self.embedding.embed(query)
        results = [
            SearchResult(record=record, score=_cosine(query_vector, self._vectors[record_id]))
            for record_id, record in self._records.items()
        ]
        return sorted(results, key=lambda item: item.score, reverse=True)[:top_k]


def evaluate_retrieval(
    store: EvidenceStore,
    cases: list[EvaluationCase],
    *,
    top_k: int = 3,
) -> EvaluationMetrics:
    if not cases:
        return EvaluationMetrics(hit_rate=0.0, mean_reciprocal_rank=0.0, cases=0)
    hits = 0
    reciprocal_rank = 0.0
    for case in cases:
        result_ids = [item.record.id for item in store.search(case.query, top_k=top_k)]
        if case.expected_record_id in result_ids:
            hits += 1
            reciprocal_rank += 1.0 / (result_ids.index(case.expected_record_id) + 1)
    count = len(cases)
    return EvaluationMetrics(
        hit_rate=hits / count,
        mean_reciprocal_rank=reciprocal_rank / count,
        cases=count,
    )
