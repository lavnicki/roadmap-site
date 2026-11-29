"""Tests for roadmap.extract (no network, no real credentials)."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock, patch

from roadmap import extract
from roadmap.models import RawSheets

FIXTURE = Path(__file__).parent / "fixtures" / "valid.json"


def _mock_service(value_ranges: list[dict]) -> MagicMock:
    service = MagicMock()
    batch_get = service.spreadsheets.return_value.values.return_value.batchGet
    batch_get.return_value.execute.return_value = {"valueRanges": value_ranges}
    return service


def test_fetch_raw_requests_exact_ranges_and_maps_values() -> None:
    value_ranges = [
        {"values": [["a", 1]]},
        {},
        {"values": [[2.5]]},
        {"values": []},
        {"values": [["x", "y", "z"]]},
    ]
    service = _mock_service(value_ranges)
    creds = MagicMock(name="credentials")
    with (
        patch("roadmap.extract.google.auth.default", return_value=(creds, None)) as adc,
        patch("roadmap.extract.discovery.build", return_value=service) as build,
    ):
        raw = extract.fetch_raw("sheet-id")

    adc.assert_called_once_with(scopes=extract.SCOPES)
    assert build.call_args.kwargs["credentials"] is creds
    assert build.call_args.args == ("sheets", "v4")
    assert build.call_args.kwargs["cache_discovery"] is False
    batch_get = service.spreadsheets.return_value.values.return_value.batchGet
    batch_get.assert_called_once_with(
        spreadsheetId="sheet-id",
        ranges=[
            "Publico!A1:O",
            "Cronograma!A1:B3",
            "Cronograma!A4:C",
            "Cronograma!E4:F",
            "'Spark & Databricks'!A1:D",
        ],
        valueRenderOption="FORMATTED_VALUE",
    )
    assert raw.publico == [["a", "1"]]
    assert raw.cronograma_totals == []
    assert raw.cronograma_left == [["2.5"]]
    assert raw.cronograma_right == []
    assert raw.modules == [["x", "y", "z"]]


def test_forbidden_columns_not_requested() -> None:
    for name, rng in extract.RANGES.items():
        if rng.startswith("Cronograma"):
            assert "!D" not in rng, name
        if "Spark" in rng:
            assert rng.endswith("D"), name
            assert "E" not in rng.split("!")[1], name
    assert extract.SCOPES == ["https://www.googleapis.com/auth/spreadsheets.readonly"]


def test_load_fixture() -> None:
    raw = extract.load_fixture(FIXTURE)
    assert isinstance(raw, RawSheets)
    assert raw.publico


def test_no_key_file_path_left() -> None:
    # Keyless auth only (ADR-15): no code path loads a service-account key.
    source = Path(extract.__file__).read_text(encoding="utf-8")
    assert not hasattr(extract, "load_sa_from_env")
    assert "service_account" not in source and "GOOGLE_SA_JSON" not in source
