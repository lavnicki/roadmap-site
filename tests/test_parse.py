"""Tests for roadmap.parse."""

from __future__ import annotations

import datetime
import json
from pathlib import Path

import pytest

from roadmap.models import RawSheets
from roadmap.parse import infer_dates, parse_ptbr_number, parse_sheets, parse_status

FIXTURE = Path(__file__).parent / "fixtures" / "valid.json"


def load_full() -> dict[str, list[list[str]]]:
    """The fixture as stored: 21-column Publico header with every evidence-layer row."""
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


def load() -> dict[str, list[list[str]]]:
    """The pre-layers view of the fixture: the 18-column header and the original 12 rows."""
    d = load_full()
    d["publico"] = [row[:18] for row in d["publico"][:13]]
    return d


@pytest.mark.parametrize(
    ("s", "expected"), [("2,0", 2.0), ("2", 2.0), (" 1,5 ", 1.5), ("14", 14.0)]
)
def test_number_ok(s: str, expected: float) -> None:
    assert parse_ptbr_number(s) == expected


@pytest.mark.parametrize("s", ["", "1.5", "abc", "1,2,3"])
def test_number_rejects(s: str) -> None:
    with pytest.raises(ValueError):
        parse_ptbr_number(s)


@pytest.mark.parametrize(
    ("s", "expected"),
    [
        ("Feito", "Done"),
        ("A fazer", "Planned"),
        ("Não feito", "Missed"),
        (" feito ", "Done"),
        ("A FAZER", "Planned"),
        ("NÃO FEITO", "Missed"),
    ],
)
def test_status_ok(s: str, expected: str) -> None:
    assert parse_status(s) == expected


def test_status_rejects() -> None:
    with pytest.raises(ValueError):
        parse_status("talvez")


def test_infer_dates_year_rollover() -> None:
    got = infer_dates(["28/12", "05/01", "06/01", "01/12"], 2026)
    assert got == [
        datetime.date(2026, 12, 28),
        datetime.date(2027, 1, 5),
        datetime.date(2027, 1, 6),
        datetime.date(2027, 12, 1),
    ]


@pytest.mark.parametrize("bad", ["31/02", "1/1", "aa/bb", "10/13", "00/01"])
def test_infer_dates_invalid(bad: str) -> None:
    with pytest.raises(ValueError, match="index 1"):
        infer_dates(["01/01", bad], 2026)


def test_infer_dates_leap_year() -> None:
    assert infer_dates(["29/02"], 2028) == [datetime.date(2028, 2, 29)]
    with pytest.raises(ValueError):
        infer_dates(["29/02"], 2027)


def test_valid_fixture() -> None:
    parsed, issues = parse_sheets(RawSheets(**load()), 2026)
    assert issues == []
    assert len(parsed.cronograma) == 10
    assert len(parsed.modules) == 2
    assert len(parsed.publico) == 12
    assert (parsed.totals.planned, parsed.totals.done, parsed.totals.missed) == (22.0, 15.0, 1.0)
    dates = [r.date for r in parsed.cronograma]
    assert dates[0] == datetime.date(2026, 12, 28)
    assert dates[2] == datetime.date(2026, 12, 30)
    assert dates[3] == datetime.date(2027, 1, 5)
    assert dates[-1] == datetime.date(2027, 1, 28)
    assert parsed.cronograma[0].row == 5
    assert parsed.cronograma[1].status == "Missed"
    delta = next(p for p in parsed.publico if p.id == "delta")
    assert delta.status_manual == "Done"
    assert delta.horas_manual == 10.0
    assert delta.descricao_en is None
    pub = next(p for p in parsed.publico if p.id == "public-proj")
    assert pub.stack == ["Python", "Airflow"]
    assert next(p for p in parsed.publico if p.id == "secret-comp").publicar is False


def test_bad_headers_each_one_issue() -> None:
    d = load()
    d["cronograma_left"][0] = ["X", "Dia", "Curso"]
    d["modules"][0] = ["Mod", "Tema", "Horas", "Status"]
    d["publico"][0] = d["publico"][0][:-2]  # 16 columns: neither current nor legacy
    parsed, issues = parse_sheets(RawSheets(**d), 2026)
    assert [(i.tab, i.rule) for i in issues] == [
        ("Cronograma", "Q1"),
        ("Spark & Databricks", "Q1"),
        ("Publico", "Q1"),
    ]
    assert parsed.cronograma == []
    assert parsed.modules == []
    assert parsed.publico == []


def test_bad_totals_label_and_value() -> None:
    d = load()
    d["cronograma_totals"][0][0] = "Foo"
    d["cronograma_totals"][1][1] = "x"
    parsed, issues = parse_sheets(RawSheets(**d), 2026)
    assert [i.rule for i in issues] == ["Q1", "Q1"]
    assert parsed.totals.planned == 0.0
    assert parsed.totals.done == 0.0
    assert parsed.totals.missed == 1.0


def test_cronograma_row_problems() -> None:
    d = load()
    d["cronograma_left"][1][0] = "31/02"  # row 5
    d["cronograma_right"][2] = ["13,0", "talvez"]  # row 6: Q3 + Q4
    d["cronograma_left"].append(["", "", ""])  # empty row ignored
    d["cronograma_right"].append(["", ""])
    parsed, issues = parse_sheets(RawSheets(**d), 2026)
    assert [(i.row, i.rule) for i in issues] == [(5, "Q2"), (6, "Q3"), (6, "Q4")]
    assert len(parsed.cronograma) == 8


def test_cronograma_misaligned_lengths_and_blank() -> None:
    d = load()
    d["cronograma_right"] = d["cronograma_right"][:-1]  # last row loses right half
    d["cronograma_left"].append(["", "", "Curso Z"])
    parsed, issues = parse_sheets(RawSheets(**d), 2026)
    assert sorted((i.row, i.rule) for i in issues) == [
        (14, "Q3"),
        (14, "Q4"),
        (15, "Q2"),
        (15, "Q3"),
        (15, "Q4"),
    ]
    assert len(parsed.cronograma) == 9


def test_leap_day_depends_on_inferred_year() -> None:
    d = load()
    d["cronograma_left"] = [["Data", "Dia", "Curso"], ["29/02", "", "A"]]
    d["cronograma_right"] = [["Horas", "Status"], ["1", "Feito"]]
    _, issues = parse_sheets(RawSheets(**d), 2027)
    assert [i.rule for i in issues] == ["Q2"]
    parsed, issues = parse_sheets(RawSheets(**d), 2028)
    assert issues == []
    assert parsed.cronograma[0].date == datetime.date(2028, 2, 29)


def test_bad_date_excluded_from_year_sequence() -> None:
    d = load()
    d["cronograma_left"] = [
        ["Data", "Dia", "Curso"],
        ["10/12", "", "A"],
        ["xx", "", "A"],
        ["05/01", "", "A"],
    ]
    d["cronograma_right"] = [["Horas", "Status"], ["1", "Feito"], ["1", "Feito"], ["1", "Feito"]]
    parsed, issues = parse_sheets(RawSheets(**d), 2026)
    assert [(i.row, i.rule) for i in issues] == [(6, "Q2")]
    assert [r.date for r in parsed.cronograma] == [
        datetime.date(2026, 12, 10),
        datetime.date(2027, 1, 5),
    ]


def test_modules_problems() -> None:
    d = load()
    d["modules"] += [
        ["x", "T", "1", "Feito"],
        ["3", "T", "1", "Não feito"],
        ["4", "T", "1", "A fazer"],
    ]
    parsed, issues = parse_sheets(RawSheets(**d), 2026)
    assert [(i.tab, i.row, i.rule) for i in issues] == [
        ("Spark & Databricks", 4, "Q5"),
        ("Spark & Databricks", 5, "Q4"),
    ]
    assert [m.number for m in parsed.modules] == [1, 2, 4]


def test_full_fixture_enables_layers() -> None:
    parsed, issues = parse_sheets(RawSheets(**load_full()), 2026)
    assert issues == []
    assert parsed.layers_enabled is True
    tipos = {p.tipo for p in parsed.publico}
    assert {"perfil", "evidencia", "skill", "infra"} <= tipos
    assert {p.tipo_competencia for p in parsed.publico if p.tipo == "competencia"} == {
        "experience",
        "practice",
        "learning",
    }
    assert [p.demo_url for p in parsed.publico if p.demo_url] == ["https://demo.example.com/agent"]


def test_publico_problems() -> None:
    d = load()
    base = d["publico"][1]
    for col, val in [(0, "outro"), (3, "um"), (13, "Planned"), (14, "abc")]:
        row = list(base)
        row[col] = val
        d["publico"].append(row)
    parsed, issues = parse_sheets(RawSheets(**d), 2026)
    assert [(i.row, i.rule) for i in issues] == [(14, "Q5"), (15, "Q5"), (16, "Q5"), (17, "Q3")]
    assert len(parsed.publico) == 12


def test_issue_messages_do_not_leak_other_columns() -> None:
    d = load()
    d["cronograma_left"][1] = ["zz", "SecretDia", "SecretCurso"]
    _, issues = parse_sheets(RawSheets(**d), 2026)
    assert issues
    assert all("SecretDia" not in i.message for i in issues)


@pytest.mark.parametrize(
    ("raw", "done", "total", "ok"),
    [
        ("70", 70.0, None, True),
        ("105/384", 105.0, 384.0, True),
        ("10,5 / 20", 10.5, 20.0, True),
        ("105/", None, None, False),
        ("a/384", None, None, False),
    ],
)
def test_horas_manual_forms(raw: str, done: float | None, total: float | None, ok: bool) -> None:
    d = load()
    row = list(d["publico"][1])
    row[1], row[13], row[14] = "manual-x", "In progress", raw
    d["publico"].append(row)
    parsed, issues = parse_sheets(RawSheets(**d), 2026)
    if ok:
        got = next(p for p in parsed.publico if p.id == "manual-x")
        got_hours = (got.status_manual, got.horas_manual, got.horas_manual_total)
        assert got_hours == ("In progress", done, total)
    else:
        assert [i.rule for i in issues] == ["Q3"]


def test_publico_17_column_header_fills_pt_fields() -> None:
    d = load()
    d["publico"][0] = [*d["publico"][0][:15], "nome_pt", "descricao_pt"][:17]
    row = list(d["publico"][1])[:15] + ["Nome Fictício", "  Descrição fictícia  "]
    d["publico"][1] = row
    d["publico"][2] = list(d["publico"][2])[:15] + ["Só nome", "   "]
    parsed, issues = parse_sheets(RawSheets(**d), 2026)
    assert issues == []
    assert parsed.publico[0].nome_pt == "Nome Fictício"
    assert parsed.publico[0].descricao_pt == "Descrição fictícia"
    assert parsed.publico[1].nome_pt == "Só nome"
    assert parsed.publico[1].descricao_pt is None  # whitespace-only


def test_publico_short_rows_pad_pt_columns() -> None:
    d = load()
    d["publico"][0] = [*d["publico"][0][:15], "nome_pt", "descricao_pt"]
    d["publico"][1] = list(d["publico"][1])[:15]
    parsed, issues = parse_sheets(RawSheets(**d), 2026)
    assert issues == []
    assert parsed.publico[0].nome_pt is None
    assert parsed.publico[0].descricao_pt is None


def test_publico_legacy_15_column_header_accepted() -> None:
    d = load()
    d["publico"][0] = list(d["publico"][0])[:15]
    parsed, issues = parse_sheets(RawSheets(**d), 2026)
    assert issues == []
    assert parsed.publico
    assert all(p.nome_pt is None and p.descricao_pt is None for p in parsed.publico)


def test_publico_wrong_header_still_errors() -> None:
    d = load()
    d["publico"][0] = [*d["publico"][0][:15], "nome_pt"]
    _, issues = parse_sheets(RawSheets(**d), 2026)
    assert [(i.tab, i.rule, i.message) for i in issues] == [("Publico", "Q1", "unexpected header")]


@pytest.mark.parametrize("width", [15, 17, 18])
def test_legacy_publico_headers_still_parse(width: int) -> None:
    d = load()
    d["publico"] = [row[:width] for row in d["publico"]]
    parsed, issues = parse_sheets(RawSheets(**d), 2026)
    assert issues == []
    assert parsed.publico
    if width < 18:
        assert all(p.tipo_competencia is None for p in parsed.publico)


@pytest.mark.parametrize("kind", ["experience", "practice", "learning"])
def test_competency_kind_parsed(kind: str) -> None:
    d = load()
    d["publico"][1][17] = kind
    parsed, issues = parse_sheets(RawSheets(**d), 2026)
    assert issues == []
    assert parsed.publico[0].tipo_competencia == kind


@pytest.mark.parametrize("bad", ["Experience", "expert", "experiência"])
def test_invalid_competency_kind_is_q5(bad: str) -> None:
    d = load()
    d["publico"][1][17] = bad
    parsed, issues = parse_sheets(RawSheets(**d), 2026)
    assert [(i.tab, i.row, i.rule) for i in issues] == [("Publico", 2, "Q5")]
    assert "tipo_competencia" in issues[0].message
    assert all(p.row != 2 for p in parsed.publico)


_NEW_COLS = ["evidencia", "aspecto", "demo_url"]


def load21() -> dict[str, list[list[str]]]:
    d = load()
    d["publico"] = [[*row, "", "", ""] for row in d["publico"]]
    d["publico"][0][-3:] = _NEW_COLS
    return d


def test_publico_21_column_header_parses_and_enables_layers() -> None:
    d = load21()
    parsed, issues = parse_sheets(RawSheets(**d), 2026)
    assert issues == []
    assert parsed.layers_enabled is True
    assert len(parsed.publico) == 12
    assert all(
        p.evidencia is None and p.aspecto is None and p.demo_url is None for p in parsed.publico
    )


@pytest.mark.parametrize("width", [15, 17, 18])
def test_layers_disabled_for_legacy_headers(width: int) -> None:
    d = load()
    d["publico"] = [row[:width] for row in d["publico"]]
    parsed, _ = parse_sheets(RawSheets(**d), 2026)
    assert parsed.layers_enabled is False


def test_layers_disabled_when_publico_empty() -> None:
    d = load()
    d["publico"] = []
    parsed, _ = parse_sheets(RawSheets(**d), 2026)
    assert parsed.layers_enabled is False


def test_new_fields_and_tipos_round_trip() -> None:
    d = load21()
    base = d["publico"][1]
    infra = list(base)
    infra[0:5] = ["infra", "example-infra", "sim", "1", "Example claim."]
    infra[18:21] = ["  .github/workflows/example.yml ", "deploy", ""]
    proj = list(base)
    proj[0:5] = ["projeto", "example-proj", "sim", "1", "Example project"]
    proj[18:21] = ["", "", "https://example.com/demo"]
    extra = []
    for tipo, rid in [("perfil", "intro-work"), ("evidencia", "ev1"), ("skill", "example-skill")]:
        r = list(base)
        r[0:5] = [tipo, rid, "sim", "1", "Example text."]
        r[17:21] = ["", "", "", ""]
        extra.append(r)
    d["publico"] += [infra, proj, *extra]
    parsed, issues = parse_sheets(RawSheets(**d), 2026)
    assert issues == []
    by_id = {p.id: p for p in parsed.publico}
    assert by_id["example-infra"].tipo == "infra"
    assert by_id["example-infra"].evidencia == ".github/workflows/example.yml"
    assert by_id["example-infra"].aspecto == "deploy"
    assert by_id["example-proj"].demo_url == "https://example.com/demo"
    assert by_id["intro-work"].tipo == "perfil"
    assert by_id["ev1"].tipo == "evidencia"
    assert by_id["example-skill"].tipo == "skill"


@pytest.mark.parametrize("bad", ["Deploy", "elsewhere"])
def test_invalid_aspecto_is_q5(bad: str) -> None:
    d = load21()
    d["publico"][1][19] = bad
    parsed, issues = parse_sheets(RawSheets(**d), 2026)
    assert [(i.tab, i.row, i.rule) for i in issues] == [("Publico", 2, "Q5")]
    assert issues[0].message == f"invalid aspecto {bad!r}"
    assert all(p.row != 2 for p in parsed.publico)
