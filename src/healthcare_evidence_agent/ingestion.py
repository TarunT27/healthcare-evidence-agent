import asyncio
import json
import re
from datetime import UTC, datetime
from typing import Any
from urllib.parse import urljoin, urlparse

import httpx

from healthcare_evidence_agent.models import EvidenceRecord

_RESOURCE_PATTERN = re.compile(r"^[A-Za-z][A-Za-z0-9]{0,63}$")


def _parse_datetime(value: str | None) -> datetime:
    if not value:
        return datetime.now(UTC)
    return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(UTC)


def _coding_display(resource: dict[str, Any]) -> str | None:
    code = resource.get("code", {})
    if code.get("text"):
        return str(code["text"])
    for coding in code.get("coding", []):
        if coding.get("display"):
            return str(coding["display"])
    return None


def _resource_text(resource: dict[str, Any]) -> str:
    parts: list[str] = []
    display = _coding_display(resource)
    if display:
        parts.append(display)
    for key in ("description", "valueString", "conclusion", "status"):
        value = resource.get(key)
        if value:
            parts.append(str(value))
    for note in resource.get("note", []):
        if isinstance(note, dict) and note.get("text"):
            parts.append(str(note["text"]))
    if not parts and resource.get("text", {}).get("div"):
        parts.append(re.sub(r"<[^>]+>", " ", str(resource["text"]["div"])))
    if not parts:
        parts.append(json.dumps(resource, sort_keys=True)[:5_000])
    return " | ".join(" ".join(part.split()) for part in parts)


def normalize_resource(resource: dict[str, Any], source_url: str) -> EvidenceRecord:
    resource_type = str(resource.get("resourceType", "Unknown"))
    resource_id = str(resource.get("id", "missing-id"))
    display = _coding_display(resource)
    title = display or str(resource.get("description") or f"{resource_type} {resource_id}")
    return EvidenceRecord(
        id=f"{resource_type}/{resource_id}",
        resource_type=resource_type,
        title=title,
        text=_resource_text(resource),
        source_url=source_url,
        updated_at=_parse_datetime(resource.get("meta", {}).get("lastUpdated")),
        metadata={
            "status": resource.get("status"),
            "synthetic": bool(resource.get("meta", {}).get("tag")),
        },
    )


def deduplicate_records(records: list[EvidenceRecord]) -> list[EvidenceRecord]:
    freshest: dict[str, EvidenceRecord] = {}
    for record in records:
        current = freshest.get(record.id)
        if current is None or record.updated_at > current.updated_at:
            freshest[record.id] = record
    return [freshest[key] for key in sorted(freshest)]


class FHIRClient:
    def __init__(
        self,
        base_url: str,
        *,
        client: httpx.AsyncClient | None = None,
        allowed_hosts: set[str] | None = None,
        max_pages: int = 25,
        max_retries: int = 3,
    ) -> None:
        parsed = urlparse(base_url)
        if parsed.scheme != "https" or not parsed.hostname:
            raise ValueError("FHIR base URL must use HTTPS")
        hosts = allowed_hosts or {parsed.hostname}
        if parsed.hostname not in hosts:
            raise ValueError("FHIR host is not allowlisted")
        self.base_url = base_url.rstrip("/") + "/"
        self.allowed_hosts = hosts
        self.max_pages = max_pages
        self.max_retries = max_retries
        self._client = client

    def _validate_url(self, url: str) -> None:
        parsed = urlparse(url)
        if parsed.scheme != "https" or parsed.hostname not in self.allowed_hosts:
            raise ValueError("FHIR pagination link is outside the allowlist")

    async def _get_json(self, client: httpx.AsyncClient, url: str) -> dict[str, Any]:
        self._validate_url(url)
        for attempt in range(self.max_retries + 1):
            response = await client.get(url, headers={"Accept": "application/fhir+json"})
            if response.status_code != 429:
                response.raise_for_status()
                payload = response.json()
                if not isinstance(payload, dict):
                    raise ValueError("FHIR response must be a JSON object")
                return payload
            if attempt == self.max_retries:
                response.raise_for_status()
            retry_after = min(float(response.headers.get("Retry-After", "1")), 5.0)
            await asyncio.sleep(max(retry_after, 0.0))
        raise RuntimeError("FHIR request retry loop ended unexpectedly")

    async def fetch_all(self, resource_type: str) -> list[EvidenceRecord]:
        if not _RESOURCE_PATTERN.fullmatch(resource_type):
            raise ValueError("Invalid FHIR resource type")
        url = urljoin(self.base_url, resource_type)
        records: list[EvidenceRecord] = []
        owns_client = self._client is None
        client = self._client or httpx.AsyncClient(timeout=15.0, follow_redirects=False)
        try:
            for _ in range(self.max_pages):
                bundle = await self._get_json(client, url)
                for entry in bundle.get("entry", []):
                    resource = entry.get("resource")
                    if isinstance(resource, dict):
                        source = str(
                            entry.get("fullUrl")
                            or urljoin(self.base_url, f"{resource_type}/{resource.get('id', '')}")
                        )
                        self._validate_url(source)
                        records.append(normalize_resource(resource, source))
                next_url = next(
                    (
                        str(link["url"])
                        for link in bundle.get("link", [])
                        if link.get("relation") == "next" and link.get("url")
                    ),
                    None,
                )
                if not next_url:
                    break
                self._validate_url(next_url)
                url = next_url
            else:
                raise RuntimeError("FHIR pagination exceeded configured page limit")
        finally:
            if owns_client:
                await client.aclose()
        return deduplicate_records(records)
