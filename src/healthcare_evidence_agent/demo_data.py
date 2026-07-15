from typing import Any

SYNTHETIC_BUNDLE: dict[str, Any] = {
    "resourceType": "Bundle",
    "type": "collection",
    "meta": {"tag": [{"code": "synthetic", "display": "Synthetic demonstration data"}]},
    "entry": [
        {
            "fullUrl": "https://example.org/fhir/DocumentReference/cms-screening-1",
            "resource": {
                "resourceType": "DocumentReference",
                "id": "cms-screening-1",
                "meta": {"lastUpdated": "2026-07-01T12:00:00Z", "tag": [{"code": "synthetic"}]},
                "status": "current",
                "description": "Synthetic diabetes screening evidence",
                "note": [
                    {
                        "text": "A1C testing is one tool used to screen for elevated blood glucose and diabetes risk."
                    }
                ],
            },
        },
        {
            "fullUrl": "https://example.org/fhir/Observation/bp-1",
            "resource": {
                "resourceType": "Observation",
                "id": "bp-1",
                "meta": {"lastUpdated": "2026-07-02T12:00:00Z", "tag": [{"code": "synthetic"}]},
                "status": "final",
                "code": {"coding": [{"display": "Synthetic blood pressure observation"}]},
                "valueString": "Systolic and diastolic values should be interpreted in clinical context.",
            },
        },
        {
            "fullUrl": "https://example.org/fhir/DocumentReference/data-quality-1",
            "resource": {
                "resourceType": "DocumentReference",
                "id": "data-quality-1",
                "meta": {"lastUpdated": "2026-07-03T12:00:00Z", "tag": [{"code": "synthetic"}]},
                "status": "current",
                "description": "Synthetic healthcare data quality guidance",
                "note": [
                    {
                        "text": "Validate schema, remove duplicate resources, and track freshness before retrieval."
                    }
                ],
            },
        },
    ],
}
