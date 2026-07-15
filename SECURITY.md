# Security Policy

## Supported version

Security fixes are applied to the latest version on the `main` branch.

## Responsible disclosure

Please report suspected vulnerabilities privately through GitHub's **Security** tab instead of opening a public issue. Include reproduction steps, impact, and any suggested mitigation.

## Data-use boundary

This repository is an educational demonstration and is not approved for protected health information, clinical decision-making, diagnosis, treatment, or medication guidance. Use only public or synthetic data.

## Controls included in the demonstration

- HTTPS-only FHIR ingestion with a hostname allowlist and pagination limits
- Pydantic request and FHIR response validation
- Parameterized PostgreSQL operations
- Environment-based secret loading
- Prompt-injection detection before retrieval or LLM generation
- Refusal of personal medical-advice requests
- Non-root, read-only application container
- Automated tests, linting, and dependency vulnerability audits

These controls are examples, not a substitute for a formal security, privacy, compliance, and clinical-governance review.
