"""Tests for the i18n catalog and helpers."""

from __future__ import annotations

from datetime import date
from pathlib import Path
from types import SimpleNamespace

import pytest

from roadmap.i18n import (
    LANGS,
    fmt_hours,
    fmt_month_year,
    fmt_pct,
    load_strings,
    localized,
)

STRINGS = Path(__file__).resolve().parents[1] / "config" / "strings.yaml"


def test_real_catalog_loads_with_equal_keys() -> None:
    catalog = load_strings(STRINGS)
    assert set(catalog) == set(LANGS)
    assert catalog["en"].keys() == catalog["pt"].keys()
    assert catalog["en"]["status.in_progress"] == "In progress"
    assert catalog["pt"]["status.done"] == "Concluído"


def test_missing_key_raises(tmp_path: Path) -> None:
    f = tmp_path / "s.yaml"
    f.write_text('en:\n  a: "x"\n  b: "y"\npt:\n  a: "z"\n', encoding="utf-8")
    with pytest.raises(ValueError, match="b"):
        load_strings(f)


def test_missing_language_raises(tmp_path: Path) -> None:
    f = tmp_path / "s.yaml"
    f.write_text('en:\n  a: "x"\n', encoding="utf-8")
    with pytest.raises(ValueError, match="pt"):
        load_strings(f)


def test_empty_value_raises(tmp_path: Path) -> None:
    f = tmp_path / "s.yaml"
    f.write_text('en:\n  a: "x"\npt:\n  a: ""\n', encoding="utf-8")
    with pytest.raises(ValueError, match="non-empty"):
        load_strings(f)


def test_localized_fallback() -> None:
    assert localized(SimpleNamespace(name="A", name_pt=None), "name", "pt") == "A"
    assert localized(SimpleNamespace(name="A", name_pt=""), "name", "pt") == "A"
    assert localized(SimpleNamespace(name="A"), "name", "pt") == "A"
    assert localized(SimpleNamespace(name="A", name_pt="B"), "name", "pt") == "B"
    assert localized(SimpleNamespace(name="A", name_pt="B"), "name", "en") == "A"


def test_formatters() -> None:
    assert fmt_hours(12, "en") == "12.0"
    assert fmt_hours(12, "pt") == "12,0"
    assert fmt_pct(38.5, "en") == "38.5%"
    assert fmt_pct(38.5, "pt") == "38,5%"
    assert fmt_month_year(date(2026, 9, 3), "en") == "Sep 2026"
    assert fmt_month_year(date(2026, 9, 3), "pt") == "set. 2026"
    assert fmt_month_year(date(2026, 1, 1), "pt") == "jan. 2026"


def test_unknown_lang_raises() -> None:
    with pytest.raises(ValueError):
        localized(SimpleNamespace(name="A"), "name", "fr")
    with pytest.raises(ValueError):
        fmt_hours(1, "fr")
    with pytest.raises(ValueError):
        fmt_pct(1, "fr")
    with pytest.raises(ValueError):
        fmt_month_year(date(2026, 1, 1), "fr")
