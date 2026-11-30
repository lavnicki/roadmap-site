"""Editorial rules for the hand-written content in ``content/``."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
CASES = sorted((ROOT / "content/cases").glob("*.md"))  # includes the *.pt.md translations
BASE_CASES = [p for p in CASES if not p.name.endswith(".pt.md")]


def test_there_is_at_least_one_case() -> None:
    assert BASE_CASES


@pytest.mark.parametrize("case", CASES, ids=lambda p: p.stem)
def test_cases_do_not_name_job_platforms(case: Path) -> None:
    # Case studies describe sources generically; job platforms are not named (slug included).
    text = f"{case.stem}\n{case.read_text(encoding='utf-8')}".lower()
    assert "linkedin" not in text


PUBLIC_DIAGRAMS = sorted((ROOT / "diagrams").glob("*.json")) + sorted(
    (ROOT / "static/diagrams").glob("*.svg")
)


@pytest.mark.parametrize("path", PUBLIC_DIAGRAMS, ids=lambda p: p.name)
def test_diagrams_follow_case_rules(path: Path) -> None:
    # Same editorial rule as the cases (R8): no job platform names, no links to private code.
    text = path.read_text(encoding="utf-8")
    assert "linkedin" not in text.lower()
    if path.suffix == ".json":
        spec = json.loads(text)
        assert "repository" not in spec["meta"]
        assert all("sources" not in c for c in spec["components"])


SOURCE_TEXT = sorted((ROOT / "static").glob("*.css")) + sorted((ROOT / "templates").rglob("*.html"))
_CONTROL = {*range(0x00, 0x09), 0x0B, 0x0C, *range(0x0E, 0x20), 0x7F}


@pytest.mark.parametrize("path", SOURCE_TEXT, ids=lambda p: p.name)
def test_stylesheets_and_templates_have_no_control_characters(path: Path) -> None:
    # A broken CSS escape once shipped a stray control char that rendered as a box (T27).
    text = path.read_text(encoding="utf-8")
    assert not [hex(ord(c)) for c in text if ord(c) in _CONTROL]
