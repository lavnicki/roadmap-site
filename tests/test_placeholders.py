"""Placeholders and the hand-written-count rule (spec derived-numbers, ADR-25, T3)."""

from __future__ import annotations

import datetime
from pathlib import Path

import pytest

from roadmap.config import load_config
from roadmap.extract import load_fixture
from roadmap.parse import parse_sheets
from roadmap.placeholders import KEYS, PlaceholderError, fill, find_handwritten_counts
from roadmap.render import render_site
from roadmap.transform import build_published

ROOT = Path(__file__).resolve().parents[1]


def test_fill_known_key() -> None:
    assert fill("{site_tests} tests", {"site_tests": "246"}) == "246 tests"


def test_fill_unknown_key_fails() -> None:
    with pytest.raises(PlaceholderError, match="unknown"):
        fill("{site_test} tests", {"site_tests": "246"})


def test_fill_known_key_without_value_fails() -> None:
    with pytest.raises(PlaceholderError, match="no value"):
        fill("{agent_tests} tests", {})


def test_fill_leaves_text_without_braces_alone() -> None:
    assert fill("plain text, 2026", {}) == "plain text, 2026"


def test_keys_are_the_design_list() -> None:
    assert KEYS == {
        "site_tests",
        "agent_tests",
        "leak_cases",
        "agent_eval_cases",
        "leak_precision",
        "leak_recall",
        "agent_specs",
        "agent_adrs",
        "finance_tests",
        "finance_adrs",
        "finance_prs",
        "factory_tests",
        "factory_adrs",
        "factory_findings",
        "factory_blockers",
    }


@pytest.mark.parametrize("key", ["tests_total", "projects_published", "deploys_succeeded"])
def test_aggregate_keys_are_gone(key: str) -> None:
    with pytest.raises(PlaceholderError, match="unknown"):
        fill("{" + key + "}", {key: "1"})


@pytest.mark.parametrize(
    "text",
    [
        "next to more than 200 automated tests",
        "Around 490 automated tests.",
        "The project has 9 specs and 11 ADRs.",
        "uma suíte de 81 casos rotulados",
        "70+ labelled cases",
        "mais de 200 testes automatizados",
        "29 tasks delivered",
        "1,234 tests",
    ],
)
def test_handwritten_counts_are_found(text: str) -> None:
    assert find_handwritten_counts(text)


@pytest.mark.parametrize(
    "text",
    [
        "{site_tests} tests · {leak_cases}-case labeled eval suite",
        "1 of 3 courses",
        "Studying since 2026",
        "tests run in CI",
        "Python 3.12 test suite",
    ],
)
def test_clean_texts_pass(text: str) -> None:
    assert find_handwritten_counts(text) == []


def _data():  # type: ignore[no-untyped-def]
    parsed, issues = parse_sheets(load_fixture(ROOT / "tests/fixtures/valid.json"), 2026)
    assert issues == []
    return parsed, build_published(
        parsed,
        config=load_config(ROOT / "tests/fixtures/site.yaml"),
        case_ids={"private-proj"},
        today=datetime.date(2027, 2, 1),
        previous=None,
        min_weeks=4,
    )


def test_render_fills_sheet_text_and_content(tmp_path: Path) -> None:
    _, data = _data()
    project = data.projects[0]
    data = data.model_copy(
        update={
            "projects": [
                project.model_copy(
                    update={"description": "{site_tests} tests", "description_pt": None}
                )
            ]
            + data.projects[1:]
        }
    )
    content = tmp_path / "content"
    (content / "cases").mkdir(parents=True)
    (content / "about.md").write_text("Suite of {leak_cases} cases.\n", encoding="utf-8")
    (content / "cases/private-proj.md").write_text("{agent_tests} tests\n", encoding="utf-8")
    values = {
        lang: {"site_tests": "246", "leak_cases": "81", "agent_tests": "815"}
        for lang in ("en", "pt")
    }
    out = tmp_path / "dist"
    render_site(data, load_config(ROOT / "tests/fixtures/site.yaml"), content, out, values=values)
    index = (out / "index.html").read_text(encoding="utf-8")
    case = (out / "cases/private-proj.html").read_text(encoding="utf-8")
    assert "246 tests" in index and "Suite of 81 cases." in index
    assert "815 tests" in case
    assert "{" not in index.split("<body>", 1)[1].split("<style", 1)[0]


def test_render_without_values_rejects_placeholders(tmp_path: Path) -> None:
    _, data = _data()
    content = tmp_path / "content"
    (content / "cases").mkdir(parents=True)
    (content / "about.md").write_text("{leak_cases} cases\n", encoding="utf-8")
    (content / "cases/private-proj.md").write_text("x\n", encoding="utf-8")
    with pytest.raises(PlaceholderError):
        render_site(data, load_config(ROOT / "tests/fixtures/site.yaml"), content, tmp_path / "o")


def test_sheet_text_rules(tmp_path: Path) -> None:
    from roadmap.validate import check_publico

    parsed, _ = _data()
    rows = [
        r.model_copy(update={"descricao_en": "Has 200 tests and {nope}."})
        if r.tipo == "projeto" and r.publicar
        else r
        for r in parsed.publico
    ]
    messages = [i.message for i in check_publico(rows, {"private-proj"})]
    assert any("unknown placeholder {nope}" in m for m in messages)
    assert any("hand-written count '200 tests'" in m for m in messages)
    assert all(i.rule == "Q5" for i in check_publico(rows, {"private-proj"}))
