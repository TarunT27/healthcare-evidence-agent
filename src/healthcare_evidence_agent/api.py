import os
from urllib.parse import urlparse

import httpx
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse

from healthcare_evidence_agent.agent import (
    EvidenceAgent,
    LangChainAnswerGenerator,
    TemplateAnswerGenerator,
)
from healthcare_evidence_agent.demo_data import SYNTHETIC_BUNDLE
from healthcare_evidence_agent.ingestion import FHIRClient, deduplicate_records, normalize_resource
from healthcare_evidence_agent.models import AgentResponse, QueryRequest
from healthcare_evidence_agent.pgvector_store import PgVectorStore
from healthcare_evidence_agent.retrieval import EvidenceStore, HashEmbedding, LocalVectorStore
from healthcare_evidence_agent.ui import HTML


def _build_store() -> EvidenceStore:
    embedding = HashEmbedding()
    database_url = os.getenv("DATABASE_URL")
    if not database_url:
        return LocalVectorStore(embedding)
    store = PgVectorStore(database_url, embedding)
    store.initialize()
    return store


def create_app() -> FastAPI:
    store = _build_store()
    generator = (
        LangChainAnswerGenerator() if os.getenv("OPENAI_API_KEY") else TemplateAnswerGenerator()
    )
    agent = EvidenceAgent(store=store, generator=generator)
    app = FastAPI(
        title="Healthcare Evidence Agent",
        version="0.1.0",
        description="Grounded FHIR evidence retrieval with citations and safety guardrails.",
    )

    @app.get("/", response_class=HTMLResponse, include_in_schema=False)
    def home() -> str:
        return HTML

    @app.get("/health")
    def health() -> dict[str, str | int]:
        return {"status": "ok", "records": store.count}

    @app.post("/v1/demo/load")
    def load_demo() -> dict[str, int]:
        records = [
            normalize_resource(entry["resource"], entry["fullUrl"])
            for entry in SYNTHETIC_BUNDLE["entry"]
        ]
        unique = deduplicate_records(records)
        store.upsert(unique)
        return {"records_loaded": len(unique), "total_records": store.count}

    @app.post("/v1/ingest/fhir/{resource_type}")
    async def ingest_fhir(resource_type: str) -> dict[str, int]:
        base_url = os.getenv("FHIR_BASE_URL", "https://hapi.fhir.org/baseR4")
        hostname = urlparse(base_url).hostname
        allowed_hosts = {
            host.strip()
            for host in os.getenv("FHIR_ALLOWED_HOSTS", hostname or "").split(",")
            if host.strip()
        }
        try:
            records = await FHIRClient(base_url, allowed_hosts=allowed_hosts).fetch_all(
                resource_type
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail="Invalid FHIR ingestion request") from exc
        except (httpx.HTTPError, RuntimeError) as exc:
            raise HTTPException(
                status_code=502, detail="FHIR source could not be ingested"
            ) from exc
        store.upsert(records)
        return {"records_loaded": len(records), "total_records": store.count}

    @app.post("/v1/query", response_model=AgentResponse)
    def query(request: QueryRequest) -> AgentResponse:
        return agent.answer(request.question, top_k=request.top_k)

    return app


app = create_app()
