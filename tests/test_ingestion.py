from datetime import UTC, datetime

import httpx
import pytest

from healthcare_evidence_agent.ingestion import FHIRClient, deduplicate_records, normalize_resource


def _observation(resource_id: str, updated: str, display: str) -> dict:
    return {
        "resourceType": "Observation",
        "id": resource_id,
        "meta": {"lastUpdated": updated},
        "status": "final",
        "code": {"coding": [{"display": display}]},
        "valueString": "Synthetic result",
    }


def test_normalizes_fhir_resource_with_auditable_source() -> None:
    resource = _observation("obs-1", "2026-07-01T12:00:00Z", "A1C test")

    record = normalize_resource(resource, "https://example.test/fhir/Observation/obs-1")

    assert record.id == "Observation/obs-1"
    assert record.title == "A1C test"
    assert "Synthetic result" in record.text
    assert record.source_url.endswith("Observation/obs-1")
    assert record.updated_at == datetime(2026, 7, 1, 12, 0, tzinfo=UTC)


def test_deduplicates_by_resource_id_and_keeps_freshest_record() -> None:
    old = normalize_resource(
        _observation("obs-1", "2026-06-01T12:00:00Z", "Old A1C"),
        "https://example.test/fhir/Observation/obs-1",
    )
    fresh = normalize_resource(
        _observation("obs-1", "2026-07-01T12:00:00Z", "Current A1C"),
        "https://example.test/fhir/Observation/obs-1",
    )

    records = deduplicate_records([old, fresh])

    assert records == [fresh]


@pytest.mark.asyncio
async def test_fetches_paginated_fhir_bundles() -> None:
    page_one = {
        "resourceType": "Bundle",
        "entry": [
            {
                "fullUrl": "https://example.test/fhir/Observation/1",
                "resource": _observation("1", "2026-07-01T00:00:00Z", "A1C"),
            }
        ],
        "link": [{"relation": "next", "url": "https://example.test/fhir/Observation?page=2"}],
    }
    page_two = {
        "resourceType": "Bundle",
        "entry": [
            {
                "fullUrl": "https://example.test/fhir/Observation/2",
                "resource": _observation("2", "2026-07-02T00:00:00Z", "Blood pressure"),
            }
        ],
        "link": [],
    }

    def handler(request: httpx.Request) -> httpx.Response:
        payload = page_two if request.url.params.get("page") == "2" else page_one
        return httpx.Response(200, json=payload, request=request)

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        fhir = FHIRClient(
            "https://example.test/fhir", client=client, allowed_hosts={"example.test"}
        )
        records = await fhir.fetch_all("Observation")

    assert [record.id for record in records] == ["Observation/1", "Observation/2"]


@pytest.mark.asyncio
async def test_retries_rate_limited_requests(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        if calls == 1:
            return httpx.Response(429, headers={"Retry-After": "0"}, request=request)
        return httpx.Response(
            200, json={"resourceType": "Bundle", "entry": [], "link": []}, request=request
        )

    async def no_sleep(_: float) -> None:
        return None

    monkeypatch.setattr("healthcare_evidence_agent.ingestion.asyncio.sleep", no_sleep)
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        fhir = FHIRClient(
            "https://example.test/fhir", client=client, allowed_hosts={"example.test"}
        )
        await fhir.fetch_all("Observation")

    assert calls == 2
