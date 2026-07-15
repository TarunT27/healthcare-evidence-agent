# Healthcare Evidence Agent

[![CI](https://github.com/TarunT27/healthcare-evidence-agent/actions/workflows/ci.yml/badge.svg)](https://github.com/TarunT27/healthcare-evidence-agent/actions/workflows/ci.yml)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-005571?logo=fastapi)](https://fastapi.tiangolo.com/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

An evidence-first healthcare AI service that ingests public FHIR resources, validates and deduplicates them, retrieves relevant context, and returns grounded answers with auditable citations. It includes explicit prompt-injection defenses and refuses requests for personal medical advice.

> **Safety:** This is an educational portfolio project. It does not provide medical advice and must not be used with protected health information (PHI).

## Why this project is different

- **Production-minded ingestion:** handles FHIR pagination, rate limits, schema validation, duplicate IDs, freshness, and source provenance.
- **Grounded RAG:** supports PostgreSQL + pgvector retrieval, with a deterministic local vector store for a zero-key demo.
- **Auditable answers:** every retrieved passage is returned as a structured citation with its source URL.
- **Healthcare guardrails:** blocks common prompt-injection attempts and refuses personal diagnosis, dosage, medication, and treatment requests.
- **Measurable quality:** includes retrieval evaluation for hit rate and mean reciprocal rank, plus 80% minimum test coverage enforced in CI.
- **Deployable service:** FastAPI, responsive browser demo, Docker Compose, PostgreSQL, optional LangChain/OpenAI generation, and automated dependency auditing.

## Architecture

```mermaid
flowchart LR
    A["Public FHIR API"] --> B["HTTPS allowlist + pagination"]
    B --> C["Validate, normalize, deduplicate"]
    C --> D[("PostgreSQL + pgvector")]
    C --> E[("Local zero-key store")]
    D --> F["Evidence retrieval"]
    E --> F
    Q["User question"] --> G["Prompt and medical-safety guardrails"]
    G --> F
    F --> H["LangChain LLM or deterministic generator"]
    H --> I["Grounded answer + source citations + disclaimer"]
```

## Try it locally

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -e ".[dev]"
uvicorn healthcare_evidence_agent.api:app --reload
```

Open [http://localhost:8000](http://localhost:8000). The browser demo automatically loads a small synthetic FHIR bundle, so no database or API key is required.

The OpenAPI explorer is available at [http://localhost:8000/docs](http://localhost:8000/docs).

### Query the synthetic evidence

```bash
curl -X POST http://localhost:8000/v1/demo/load
curl -X POST http://localhost:8000/v1/query \
  -H "Content-Type: application/json" \
  -d '{"question":"What evidence discusses A1C screening?","top_k":3}'
```

### Ingest a public FHIR resource

The default source is the public HAPI FHIR test server. Set `FHIR_BASE_URL` and `FHIR_ALLOWED_HOSTS` to use another approved HTTPS source.

```bash
curl -X POST http://localhost:8000/v1/ingest/fhir/Observation
```

The client follows FHIR `next` links up to a configured safety limit, respects `429 Retry-After`, validates every pagination and resource URL against the host allowlist, and keeps the freshest copy of duplicate resource IDs.

## Run with PostgreSQL + pgvector

```bash
cp .env.example .env
# Replace the example database password in .env before starting.
docker compose up --build
```

When `DATABASE_URL` is present, the service creates a pgvector-backed evidence table and HNSW cosine index. Without it, the service uses the in-memory demo store.

## Optional LangChain LLM generation

Set `OPENAI_API_KEY` in your local `.env` to enable the LangChain answer generator. Without a key, the application still demonstrates the complete ingestion, retrieval, citation, guardrail, API, and evaluation workflow with a deterministic answer generator.

Secrets are read only from environment variables and are excluded from version control.

## Evaluation and tests

```bash
python scripts/evaluate.py
pytest
ruff check .
python -m pip_audit --skip-editable
```

The evaluation harness reports:

- **Hit Rate@K:** whether the expected evidence appears in the top results.
- **Mean Reciprocal Rank:** how highly the expected evidence is ranked.
- **Case count:** the number of reproducible benchmark questions.

Current synthetic benchmark: **100% Hit Rate@3**, **1.00 MRR**, across 3 reproducible cases. The test suite currently reports **91% statement coverage**.

The test suite covers ingestion retries and pagination, freshness-aware deduplication, guardrail decisions, retrieval metrics, pgvector parameterization, citations, and an end-to-end API flow.

## API surface

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/health` | Service and evidence-store health |
| `POST` | `/v1/demo/load` | Load synthetic, non-PHI FHIR evidence |
| `POST` | `/v1/ingest/fhir/{resource_type}` | Ingest an allowlisted public FHIR resource |
| `POST` | `/v1/query` | Retrieve evidence and return a guarded, cited answer |

## Security and privacy choices

- No patient records, PHI, or production clinical data are included.
- External ingestion is HTTPS-only and protected by an explicit hostname allowlist.
- FHIR resource types are validated before URL construction.
- Database operations use parameterized queries.
- The API validates question length and retrieval limits with Pydantic.
- Prompt-injection and personal-medical-advice checks occur before retrieval or any LLM call.
- The container runs as a non-root user with a read-only application filesystem.
- CI runs tests, linting, and dependency vulnerability auditing.

See [SECURITY.md](SECURITY.md) for responsible disclosure and usage boundaries.

## Deliberate limitations

This focused portfolio build is not a clinical decision-support system. A production deployment would add authenticated access, structured audit logs, formal clinical content governance, model and retrieval monitoring, encryption key management, and an approved HIPAA-compliant infrastructure review.
