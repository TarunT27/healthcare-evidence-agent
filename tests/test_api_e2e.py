from datetime import UTC, datetime

import httpx
import pytest

from healthcare_evidence_agent.api import create_app
from healthcare_evidence_agent.ingestion import FHIRClient
from healthcare_evidence_agent.models import EvidenceRecord


async def test_user_can_load_demo_data_and_query_grounded_evidence() -> None:
    transport = httpx.ASGITransport(app=create_app())
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        home = await client.get("/")
        health = await client.get("/health")
        load = await client.post("/v1/demo/load")
        query = await client.post(
            "/v1/query",
            json={"question": "What evidence discusses A1C screening?", "top_k": 3},
        )

    assert home.status_code == 200
    assert "Healthcare Evidence Agent" in home.text
    assert health.status_code == 200
    assert health.json()["status"] == "ok"
    assert load.status_code == 200
    assert load.json()["records_loaded"] >= 3
    assert query.status_code == 200
    assert query.json()["citations"]
    assert "not medical advice" in query.json()["disclaimer"].lower()


async def test_api_rejects_oversized_question() -> None:
    transport = httpx.ASGITransport(app=create_app())
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post("/v1/query", json={"question": "x" * 2001})

    assert response.status_code == 422


async def test_user_can_ingest_configured_live_fhir_source(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def fake_fetch(_self, resource_type: str):
        assert resource_type == "Observation"
        return [
            EvidenceRecord(
                id="Observation/live-1",
                resource_type="Observation",
                title="Public synthetic observation",
                text="FHIR API evidence",
                source_url="https://hapi.fhir.org/baseR4/Observation/live-1",
                updated_at=datetime(2026, 7, 1, tzinfo=UTC),
            )
        ]

    monkeypatch.setattr(FHIRClient, "fetch_all", fake_fetch)
    transport = httpx.ASGITransport(app=create_app())
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post("/v1/ingest/fhir/Observation")

    assert response.status_code == 200
    assert response.json()["records_loaded"] == 1
