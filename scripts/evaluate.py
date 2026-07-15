"""Run a small, reproducible retrieval benchmark against synthetic FHIR evidence."""

import json
from dataclasses import asdict

from healthcare_evidence_agent.demo_data import SYNTHETIC_BUNDLE
from healthcare_evidence_agent.ingestion import deduplicate_records, normalize_resource
from healthcare_evidence_agent.retrieval import (
    EvaluationCase,
    HashEmbedding,
    LocalVectorStore,
    evaluate_retrieval,
)


def main() -> None:
    store = LocalVectorStore(HashEmbedding())
    records = [
        normalize_resource(entry["resource"], entry["fullUrl"])
        for entry in SYNTHETIC_BUNDLE["entry"]
    ]
    store.upsert(deduplicate_records(records))
    cases = [
        EvaluationCase(
            query="What evidence discusses A1C screening?",
            expected_record_id="DocumentReference/cms-screening-1",
        ),
        EvaluationCase(
            query="How is healthcare data freshness and deduplication handled?",
            expected_record_id="DocumentReference/data-quality-1",
        ),
        EvaluationCase(
            query="Which evidence includes systolic and diastolic values?",
            expected_record_id="Observation/bp-1",
        ),
    ]
    metrics = evaluate_retrieval(store, cases, top_k=3)
    print(json.dumps({"top_k": 3, **asdict(metrics)}, indent=2))


if __name__ == "__main__":
    main()
