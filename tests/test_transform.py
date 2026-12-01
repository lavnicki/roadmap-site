"""Checks build_published against tests/fixtures/EXPECTED.md."""

from __future__ import annotations

import datetime
from pathlib import Path

import pytest

from roadmap.config import load_config
from roadmap.extract import load_fixture
from roadmap.models import Delivery, ParsedSheets, PublishedData
from roadmap.parse import parse_sheets
from roadmap.transform import _competency_status, build_published, missing_pt_warnings

ROOT = Path(__file__).resolve().parents[1]
TODAY = datetime.date(2027, 2, 1)


@pytest.fixture(scope="module")
def parsed() -> ParsedSheets:
    result, issues = parse_sheets(load_fixture(ROOT / "tests/fixtures/valid.json"), 2026)
    assert issues == []
    return result


def _build(parsed: ParsedSheets, **kw: object) -> PublishedData:
    args: dict[str, object] = {
        "config": load_config(ROOT / "tests/fixtures/site.yaml"),
        "case_ids": {"private-proj"},
        "today": TODAY,
        "previous": None,
        "min_weeks": 4,
    }
    args.update(kw)
    return build_published(parsed, **args)  # type: ignore[arg-type]


def test_courses(parsed: ParsedSheets) -> None:
    data = _build(parsed)
    courses = {c.id: c for c in data.courses}
    assert list(courses) == ["alpha", "beta", "delta"]
    a, b, d = courses["alpha"], courses["beta"], courses["delta"]
    assert (a.hours_done, a.hours_planned, a.status) == (6.5, 9.5, "In progress")
    assert [(m.id, m.status) for m in a.modules] == [("alpha-m1", "Done"), ("alpha-m2", "Planned")]
    assert (b.hours_done, b.hours_planned, b.status) == (6.5, 8.5, "In progress")
    assert (d.hours_done, d.hours_planned, d.status) == (10.0, 10.0, "Done")
    assert d.credential_url == "https://example.com/cred/delta"
    assert a.credential_url is None


def test_competencies(parsed: ParsedSheets) -> None:
    comps = {c.id: c for c in _build(parsed).competencies}
    assert list(comps) == ["data-platforms", "llm-engineering", "practice-comp"]
    dp, llm = comps["data-platforms"], comps["llm-engineering"]
    # ADR-22: an experience competency carries no percentage, only its courses' own hours.
    assert (dp.kind, dp.pct, dp.status) == ("experience", None, "In progress")
    assert (dp.hours_done, dp.hours_planned) == (23.0, 28.0)
    assert dp.courses == ["alpha", "beta", "delta"]
    assert dp.projects == ["public-proj"]
    # No course hours, but a public project: hands-on work in progress, still no % bar.
    assert (llm.kind, llm.status, llm.pct, llm.courses) == ("learning", "In progress", None, [])
    assert llm.projects == ["private-proj"]


def test_experience_evidence_ordered_by_ordem(parsed: ParsedSheets) -> None:
    comps = {c.id: c for c in _build(parsed).competencies}
    dp = comps["data-platforms"]
    assert [b.text for b in dp.evidence] == [
        "Example evidence one.",
        "Example evidence two.",
        "Example evidence three.",
    ]
    assert dp.evidence[0].text_pt == "Evidência de exemplo um." and dp.evidence[1].text_pt is None
    assert comps["llm-engineering"].evidence == [] and comps["practice-comp"].evidence == []
    assert dp.practice_links == [] and comps["llm-engineering"].practice_links == []


def test_practice_competency_has_no_percentage_and_links_projects(parsed: ParsedSheets) -> None:
    practice = {c.id: c for c in _build(parsed).competencies}["practice-comp"]
    assert (practice.kind, practice.pct, practice.status) == ("practice", None, "In progress")
    assert practice.projects == ["public-proj", "private-proj"]
    assert practice.practice_links == ["public-proj", "private-proj"]


def test_practice_links_only_projects_with_public_infra(parsed: ParsedSheets) -> None:
    rows = [
        r.model_copy(update={"publicar": False})
        if r.tipo == "infra" and r.pai == "private-proj"
        else r
        for r in parsed.publico
    ]
    comps = {c.id: c for c in _build(parsed.model_copy(update={"publico": rows})).competencies}
    assert comps["practice-comp"].projects == ["public-proj", "private-proj"]
    assert comps["practice-comp"].practice_links == ["public-proj"]


def test_learning_competency_keeps_its_percentage(parsed: ParsedSheets) -> None:
    rows = [
        r.model_copy(update={"tipo_competencia": "learning"}) if r.id == "data-platforms" else r
        for r in parsed.publico
    ]
    dp = _build(parsed.model_copy(update={"publico": rows})).competencies[0]
    assert (dp.kind, dp.pct) == ("learning", 82.1)


def test_projects(parsed: ParsedSheets) -> None:
    projects = {p.id: p for p in _build(parsed).projects}
    assert list(projects) == ["public-proj", "private-proj"]
    assert projects["public-proj"].repo_url == "https://github.com/example/public-proj"
    assert projects["public-proj"].case_path is None
    assert projects["private-proj"].repo_url is None
    assert projects["private-proj"].case_path == "cases/private-proj.html"
    assert projects["public-proj"].stack == ["Python", "Airflow"]
    assert projects["public-proj"].demo_url is None
    assert projects["private-proj"].demo_url == "https://demo.example.com/agent"


def test_infra_claims_ordered_by_aspect_then_ordem(parsed: ParsedSheets) -> None:
    projects = {p.id: p for p in _build(parsed).projects}
    assert [(c.aspect, c.id) for c in projects["public-proj"].infra] == [
        ("where", "pub-where"),
        ("deploy", "pub-deploy-1"),
        ("deploy", "pub-deploy-2"),
        ("permissions", "pub-permissions"),
    ]
    assert [(c.aspect, c.id) for c in projects["private-proj"].infra] == [
        ("where", "priv-where"),
        ("failure", "priv-failure"),
    ]
    assert projects["public-proj"].infra[3].text_pt == "Afirmação de permissões de exemplo."


def test_evidence_url_only_for_this_repository(parsed: ParsedSheets) -> None:
    projects = {p.id: p for p in _build(parsed).projects}
    urls = [c.evidence_url for c in projects["public-proj"].infra]
    base = "https://github.com/example/public-proj/blob/main/"
    assert urls[0] == base + ".github/workflows/publish.yml"
    assert urls[3] == base + "infra/wif.tf"
    assert all(c.evidence_url is None for c in projects["private-proj"].infra)
    # Trailing slashes on either side are ignored.
    cfg = load_config(ROOT / "tests/fixtures/site.yaml")
    slashed = cfg.model_copy(update={"repo_url": cfg.repo_url + "/"})
    rows = [
        r.model_copy(update={"url": (r.url or "") + "/"}) if r.id == "public-proj" else r
        for r in parsed.publico
    ]
    data = _build(parsed.model_copy(update={"publico": rows}), config=slashed)
    assert data.projects[0].infra[0].evidence_url == urls[0]
    # A project that is not this repository gets no link, even with an evidence path.
    other = cfg.model_copy(update={"repo_url": "https://github.com/example/other"})
    assert all(c.evidence_url is None for c in _build(parsed, config=other).projects[0].infra)


def _delivery() -> Delivery:
    return Delivery(
        projects_published=2,
        site_tests=250,
        agent_tests=40,
        leak_cases=2,
        leak_precision=1.0,
        leak_recall=1.0,
        agent_eval_cases=12,
        agent_specs=3,
        agent_adrs=4,
        agent_snapshot_date=datetime.date(2027, 1, 20),
        tasks_since_launch=0,
    )


def test_project_counts_come_from_project_metrics(parsed: ParsedSheets) -> None:
    projects = {p.id: p for p in _build(parsed, delivery=_delivery()).projects}
    assert (projects["public-proj"].tests, projects["public-proj"].eval_cases) == (250, 2)
    assert (projects["private-proj"].tests, projects["private-proj"].eval_cases) == (40, 12)
    # Without a delivery, or without a mapping, the counts are None.
    assert all(p.tests is None and p.eval_cases is None for p in _build(parsed).projects)
    cfg = load_config(ROOT / "tests/fixtures/site.yaml").model_copy(update={"project_metrics": {}})
    unmapped = _build(parsed, config=cfg, delivery=_delivery()).projects
    assert all(p.tests is None and p.eval_cases is None for p in unmapped)
    partial = cfg.model_copy(update={"project_metrics": {"public-proj": {"tests": "agent_tests"}}})
    mixed = {p.id: p for p in _build(parsed, config=partial, delivery=_delivery()).projects}
    assert (mixed["public-proj"].tests, mixed["public-proj"].eval_cases) == (40, None)


def test_profile_from_perfil_rows_and_skills(parsed: ParsedSheets) -> None:
    prof = _build(parsed).profile
    assert prof.headline == "Senior Data Engineer"
    assert (prof.intro_work, prof.intro_work_pt) == (
        "Example work introduction.",
        "Introdução de trabalho de exemplo.",
    )
    assert (prof.intro_direction, prof.intro_direction_pt) == (
        "Example direction introduction.",
        None,
    )
    assert prof.meta == "Example meta description of the portfolio."
    assert prof.meta_pt == "Descrição de exemplo do portfólio."
    # Sheet order by ``ordem``; the unpublished skill is absent.
    assert prof.skills == ["Example Skill A", "Example Skill B"]


def test_profile_without_perfil_rows_is_empty(parsed: ParsedSheets) -> None:
    rows = [r for r in parsed.publico if r.tipo not in ("perfil", "skill")]
    prof = _build(parsed.model_copy(update={"publico": rows})).profile
    assert (prof.intro_work, prof.intro_direction, prof.meta) == ("", "", "")
    assert (prof.intro_work_pt, prof.intro_direction_pt, prof.meta_pt) == (None, None, None)
    assert prof.skills == []


def test_new_tipos_never_become_courses_competencies_or_projects(parsed: ParsedSheets) -> None:
    data = _build(parsed)
    new_ids = {r.id for r in parsed.publico if r.tipo in ("perfil", "evidencia", "skill", "infra")}
    listed = {c.id for c in data.courses} | {c.id for c in data.competencies}
    listed |= {p.id for p in data.projects}
    assert new_ids.isdisjoint(listed)


def test_unpublished_infra_row_is_not_published(parsed: ParsedSheets) -> None:
    rows = [
        r.model_copy(update={"publicar": False}) if r.id == "pub-where" else r
        for r in parsed.publico
    ]
    infra = _build(parsed.model_copy(update={"publico": rows})).projects[0].infra
    assert "pub-where" not in [c.id for c in infra]


def test_kpis(parsed: ParsedSheets) -> None:
    k = _build(parsed).kpis
    assert (k.hours_done, k.hours_planned_total, k.pct_plan) == (23.0, 28.0, 82.1)
    assert (k.courses_done, k.courses_total) == (1, 3)
    assert k.study_start == datetime.date(2026, 12, 28)


def test_weekly(parsed: ParsedSheets) -> None:
    weekly = [(p.week_start.isoformat(), p.hours_done_cum) for p in _build(parsed).weekly]
    assert weekly == [
        ("2026-12-28", 5.0),
        ("2027-01-04", 9.0),
        ("2027-01-11", 10.5),
        ("2027-01-18", 13.0),
    ]
    assert _build(parsed, min_weeks=5).weekly == []


def test_nothing_private_leaks(parsed: ParsedSheets) -> None:
    dumped = _build(parsed).model_dump_json()
    hidden_values = ("secret-comp", "Secret Competency", "hidden-proj", "gamma", "Interno X")
    for hidden in hidden_values:
        assert hidden not in dumped


def test_deterministic(parsed: ParsedSheets) -> None:
    assert _build(parsed).model_dump_json() == _build(parsed).model_dump_json()


def test_data_updated_at_kept_when_unchanged(parsed: ParsedSheets) -> None:
    first = _build(parsed)
    later = _build(parsed, today=TODAY + datetime.timedelta(days=3), previous=first)
    assert later.data_updated_at == TODAY
    assert later == first


def test_data_updated_at_moves_when_changed(parsed: ParsedSheets) -> None:
    first = _build(parsed)
    changed = parsed.model_copy(update={"cronograma": parsed.cronograma[:-2]})
    later_day = TODAY + datetime.timedelta(days=3)
    later = _build(changed, today=later_day, previous=first)
    assert later.data_updated_at == later_day


@pytest.mark.parametrize(
    ("done", "planned", "courses", "projects", "expected"),
    [
        (0.0, 0.0, [], False, "Planned"),
        (0.0, 0.0, [], True, "In progress"),
        (0.0, 0.0, ["Planned"], False, "Planned"),
        (0.0, 0.0, ["In progress"], False, "In progress"),
        (0.0, 0.0, ["Done", "In progress"], False, "In progress"),
        (0.0, 0.0, ["Done"], False, "Done"),
        (10.0, 10.0, ["Done", "In progress"], False, "In progress"),
        (10.0, 10.0, ["Done"], False, "Done"),
        (0.0, 8.0, ["Planned"], False, "Not started"),
        (2.0, 8.0, ["In progress"], False, "In progress"),
    ],
)
def test_competency_status_rules(
    done: float, planned: float, courses: list[str], projects: bool, expected: str
) -> None:
    assert _competency_status(done, planned, courses, projects) == expected


def test_studying_since_overrides_study_start(parsed: ParsedSheets) -> None:
    config = load_config(ROOT / "tests/fixtures/site.yaml").model_copy(
        update={"studying_since": datetime.date(2026, 9, 1)}
    )
    assert _build(parsed, config=config).kpis.study_start == datetime.date(2026, 9, 1)
    assert _build(parsed).kpis.study_start == datetime.date(2026, 12, 28)  # from the Cronograma


def _with_pt(parsed: ParsedSheets, ids: set[str]) -> ParsedSheets:
    rows = [
        r.model_copy(update={"nome_pt": f"pt {r.id}", "descricao_pt": f"desc pt {r.id}"})
        if r.id in ids
        else r
        for r in parsed.publico
    ]
    return parsed.model_copy(update={"publico": rows})


def test_pt_fields_copied(parsed: ParsedSheets) -> None:
    ids = {r.id for r in parsed.publico}
    data = _build(_with_pt(parsed, ids))
    comp = data.competencies[0]
    assert (comp.name_pt, comp.description_pt) == (f"pt {comp.id}", f"desc pt {comp.id}")
    assert data.courses[0].name_pt == f"pt {data.courses[0].id}"
    assert data.courses[0].modules[0].name_pt == f"pt {data.courses[0].modules[0].id}"
    proj = data.projects[0]
    assert (proj.title_pt, proj.description_pt) == (f"pt {proj.id}", f"desc pt {proj.id}")
    assert missing_pt_warnings(data) == []


def test_missing_pt_warns_without_failing(parsed: ParsedSheets) -> None:
    data = _build(parsed)
    assert data.courses[0].name_pt is None
    warnings = missing_pt_warnings(data)
    assert warnings
    assert all(w.severity == "warning" for w in warnings)
    messages = {w.message for w in warnings}
    assert "missing PT translation: curso alpha name_pt" in messages
    assert "missing PT translation: modulo alpha-m1 name_pt" in messages
    # Unpublished rows never warn.
    unpublished = {r.id for r in parsed.publico if not r.publicar}
    assert unpublished
    assert not any(f" {i} " in m for i in unpublished for m in messages)


def test_pt_row_has_no_warning(parsed: ParsedSheets) -> None:
    data = _build(_with_pt(parsed, {"alpha"}))
    messages = {w.message for w in missing_pt_warnings(data)}
    assert "missing PT translation: curso alpha name_pt" not in messages
    assert "missing PT translation: curso beta name_pt" in messages


def _drop_pt_keys(value: object) -> object:
    if isinstance(value, dict):
        return {k: _drop_pt_keys(v) for k, v in value.items() if not k.endswith("_pt")}
    if isinstance(value, list):
        return [_drop_pt_keys(v) for v in value]
    return value


def test_published_json_loads_without_pt_fields() -> None:
    # A snapshot written before the PT fields existed must still load (ADR-21): strip every
    # *_pt key from the real snapshot, whatever it holds today, and validate it.
    import json

    raw = json.loads((ROOT / "data/published.json").read_text(encoding="utf-8"))
    raw["schema_version"] = 2  # the live snapshot may still be v1 until the next publish
    data = PublishedData.model_validate(_drop_pt_keys(raw))
    assert data.competencies
    assert all(c.name_pt is None for c in data.competencies)


def test_operations_alone_do_not_move_the_data_date(parsed: ParsedSheets) -> None:
    # ADR-26: the deploy count changes daily; "Data last updated" tracks content only.
    from roadmap.models import Operations

    ops = Operations(
        deploys_succeeded=1,
        first_deploy=datetime.date(2027, 1, 1),
        fetched_at=TODAY,
    )
    first = _build(parsed, operations=ops)
    later_ops = ops.model_copy(update={"deploys_succeeded": 2})
    second = _build(
        parsed, today=TODAY + datetime.timedelta(days=1), previous=first, operations=later_ops
    )
    assert second.data_updated_at == TODAY
    assert second.operations == later_ops
