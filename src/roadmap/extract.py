"""Extract the allowed ranges from the Google Sheet (ADR-04: minimization at the source)."""

from __future__ import annotations

import json
from pathlib import Path

import google.auth
from googleapiclient import discovery

from roadmap.models import RawSheets

RANGES: dict[str, str] = {
    "publico": "Publico!A1:U",  # R: tipo_competencia (ADR-22); S-U: evidencia, aspecto, demo_url
    "cronograma_totals": "Cronograma!A1:B3",
    "cronograma_left": "Cronograma!A4:C",
    "cronograma_right": "Cronograma!E4:F",
    "modules": "'Spark & Databricks'!A1:D",
}
SCOPES = ["https://www.googleapis.com/auth/spreadsheets.readonly"]


def fetch_raw(sheet_id: str) -> RawSheets:
    """Read all allowed ranges with a single ``batchGet`` call.

    Credentials come from Application Default Credentials (ADR-15): in CI, the file written by
    google-github-actions/auth (keyless, impersonating the reader); locally, ``gcloud auth
    application-default login --impersonate-service-account=<reader>``. No key file anywhere.
    """
    credentials, _ = google.auth.default(scopes=SCOPES)
    service = discovery.build("sheets", "v4", credentials=credentials, cache_discovery=False)
    response = (
        service.spreadsheets()
        .values()
        .batchGet(
            spreadsheetId=sheet_id,
            ranges=list(RANGES.values()),
            valueRenderOption="FORMATTED_VALUE",
        )
        .execute()
    )
    value_ranges = response.get("valueRanges", [])
    data: dict[str, list[list[str]]] = {}
    for key, value_range in zip(RANGES, value_ranges, strict=True):
        rows = value_range.get("values", [])
        data[key] = [[str(cell) for cell in row] for row in rows]
    return RawSheets.model_validate(data)


def load_fixture(path: Path) -> RawSheets:
    """Load a ``RawSheets`` from a UTF-8 JSON fixture."""
    return RawSheets.model_validate(json.loads(Path(path).read_text(encoding="utf-8")))
