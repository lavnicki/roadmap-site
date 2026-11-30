"""Editorial rules for the hand-written content in ``content/``."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
CASES = sorted((ROOT / "content/cases").glob("*.md"))  # includes the *.pt.md translations
BASE_CASES = [p for p in CASES if not p.name.endswith(".pt.md")]
JOB_PLATFORMS = (
    "linkedin",
    "himalayas",
    "jobicy",
    "greenhouse",
    "lever",
    "ashby",
    "indeed",
    "glassdoor",
    "gupy",
    "workable",
    "remotive",
)


def test_there_is_at_least_one_case() -> None:
    assert BASE_CASES


@pytest.mark.parametrize("case", CASES, ids=lambda p: p.stem)
def test_cases_do_not_name_job_platforms(case: Path) -> None:
    # Case studies describe sources generically; job boards, job APIs and hiring systems are
    # not named (slug included). Spec data-platform-positioning R8.
    text = f"{case.stem}\n{case.read_text(encoding='utf-8')}".lower()
    assert [p for p in JOB_PLATFORMS if re.search(rf"\b{p}\b", text)] == []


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


def test_portuguese_texts_avoid_private_vocabulary() -> None:
    # PT text is held to the same rules as EN (spec i18n-pt-en, R5): a word that only exists in
    # the private sheet tabs would block the deploy, so catch it here first.
    import yaml

    from roadmap.leakscan import _vocab_regex, load_guardrails, normalize

    guardrails = load_guardrails(ROOT / "config/guardrails.yaml")
    strings = yaml.safe_load((ROOT / "config/strings.yaml").read_text(encoding="utf-8"))
    site = yaml.safe_load((ROOT / "config/site.yaml").read_text(encoding="utf-8"))
    texts = {
        "config/strings.yaml (pt)": "\n".join(strings["pt"].values()),
        "config/site.yaml (pt)": yaml.safe_dump(site.get("pt") or {}, allow_unicode=True),
    }
    for path in sorted((ROOT / "content").rglob("*.pt.md")):
        texts[path.relative_to(ROOT).as_posix()] = path.read_text(encoding="utf-8")
    for name, text in texts.items():
        hits = [w for w in guardrails.private_vocabulary if _vocab_regex(w).search(normalize(text))]
        assert hits == [], (name, hits)


LINTED_TEXT = sorted((ROOT / "content").rglob("*.md")) + [
    ROOT / "config/strings.yaml",
    ROOT / "config/site.yaml",
    ROOT / "README.md",
]


def test_no_handwritten_counts_in_public_text() -> None:
    # ADR-25: every count shown on the site is a placeholder filled at build time.
    from roadmap.placeholders import find_handwritten_counts

    hits = {
        p.relative_to(ROOT).as_posix(): find_handwritten_counts(p.read_text(encoding="utf-8"))
        for p in LINTED_TEXT
    }
    assert {k: v for k, v in hits.items() if v} == {}
