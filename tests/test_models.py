from __future__ import annotations

import datetime
from pathlib import Path

import pytest
from pydantic import ValidationError

from roadmap.config import load_config
from roadmap.models import (
    Bullet,
    Competency,
    CronogramaTotals,
    InfraClaim,
    Issue,
    Link,
    Profile,
    Project,
    PublishedData,
    WeeklyPoint,
)

ROOT = Path(__file__).resolve().parent.parent


def test_issue_format_with_row() -> None:
    issue = Issue(tab="Cronograma", row=12, rule="Q3", message="bad date")
    assert issue.format() == "[Q3] Cronograma row 12: bad date"


def test_issue_format_without_row() -> None:
    issue = Issue(tab="Cronograma", row=None, rule="Q3", message="bad date")
    assert issue.format() == "[Q3] Cronograma: bad date"


def test_extra_forbidden() -> None:
    with pytest.raises(ValidationError):
        CronogramaTotals(planned=1, done=1, missed=0, unknown=1)  # type: ignore[call-arg]
    with pytest.raises(ValidationError):
        Link(label="a", url="b", extra="x")  # type: ignore[call-arg]


def test_frozen() -> None:
    point = WeeklyPoint(week_start=datetime.date(2026, 11, 16), hours_done_cum=4.0)
    with pytest.raises(ValidationError):
        point.hours_done_cum = 5.0  # type: ignore[misc]


def test_load_config() -> None:
    cfg = load_config(ROOT / "config" / "site.yaml")
    assert cfg.start_year == 2026
    assert cfg.chart_min_weeks == 4
    assert all(isinstance(link, Link) for link in cfg.links)


def test_bullet_and_infra_claim() -> None:
    assert Bullet(text="x").text_pt is None
    claim = InfraClaim(id="a", aspect="where", text="x", evidence_url=None)
    assert claim.text_pt is None
    with pytest.raises(ValidationError):
        InfraClaim(id="a", aspect="elsewhere", text="x", evidence_url=None)  # type: ignore[arg-type]
    with pytest.raises(ValidationError):
        InfraClaim(id="a", aspect="where", text="x")  # type: ignore[call-arg]


def test_competency_kinds_and_defaults() -> None:
    base = {
        "id": "c",
        "name": "C",
        "description": "d",
        "order": 1,
        "status": "In progress",
        "pct": None,
        "hours_done": 0.0,
        "hours_planned": 0.0,
        "courses": [],
        "projects": [],
    }
    for kind in ("experience", "practice", "learning"):
        comp = Competency(**base, kind=kind)  # type: ignore[arg-type]
        assert comp.evidence == [] and comp.practice_links == []
    with pytest.raises(ValidationError):
        Competency(**base, kind="study")  # type: ignore[arg-type]


def test_project_new_fields_default() -> None:
    project = Project(
        id="p", title="P", description="d", stack=[], competencies=[], repo_url=None, case_path=None
    )
    assert (project.demo_url, project.infra, project.tests, project.eval_cases) == (
        None,
        [],
        None,
        None,
    )


def test_profile_drops_summary_and_subtitle() -> None:
    profile = Profile(name="N", headline="H", links=[])
    assert (profile.intro_work, profile.intro_direction, profile.meta) == ("", "", "")
    assert (profile.intro_work_pt, profile.intro_direction_pt, profile.meta_pt) == (
        None,
        None,
        None,
    )
    assert profile.skills == []
    for key in ("summary", "subtitle"):
        with pytest.raises(ValidationError):
            Profile(name="N", headline="H", links=[], **{key: "x"})  # type: ignore[arg-type]


def _v2_snapshot() -> dict[str, object]:
    return {
        "schema_version": 2,
        "data_updated_at": "2027-01-01",
        "profile": {
            "name": "N",
            "headline": "H",
            "subtitle": "Sub",
            "summary": "Example summary.",
            "links": [],
        },
        "kpis": {
            "hours_done": 1.0,
            "hours_planned_total": 2.0,
            "pct_plan": 50.0,
            "courses_done": 0,
            "courses_total": 1,
            "study_start": "2026-12-28",
        },
        "competencies": [
            {
                "id": "c",
                "name": "C",
                "description": "d",
                "order": 1,
                "kind": "experience",
                "status": "In progress",
                "pct": None,
                "hours_done": 1.0,
                "hours_planned": 2.0,
                "courses": [],
                "projects": ["p"],
            }
        ],
        "courses": [],
        "projects": [
            {
                "id": "p",
                "title": "P",
                "description": "d",
                "stack": [],
                "competencies": ["c"],
                "repo_url": None,
                "case_path": None,
            }
        ],
        "weekly": [],
        "delivery": {
            "projects_published": 2,
            "site_tests": 1,
            "agent_tests": 2,
            "leak_cases": 3,
            "leak_precision": 1.0,
            "leak_recall": 1.0,
            "agent_eval_cases": 4,
            "agent_specs": 5,
            "agent_adrs": 6,
            "agent_snapshot_date": "2027-01-01",
            "tasks_since_launch": 7,
        },
        "operations": {
            "deploys_succeeded": 3,
            "first_deploy": "2026-12-01",
            "fetched_at": "2027-01-01",
        },
    }


def test_v2_snapshot_loads_as_v3() -> None:
    data = PublishedData.model_validate(_v2_snapshot())
    assert data.schema_version == 3

    assert data.profile.headline == "H" and data.profile.intro_work == ""
    assert data.competencies[0].evidence == [] and data.projects[0].infra == []
    # ADR-31: the removed aggregates are dropped, not rejected.
    assert not hasattr(data, "operations")
    assert data.delivery is not None and data.delivery.site_tests == 1
    assert "projects_published" not in data.delivery.model_dump()
    assert "tasks_since_launch" not in data.delivery.model_dump()


def test_published_snapshot_in_the_repo_loads() -> None:
    path = Path(__file__).resolve().parents[1] / "data/published.json"
    data = PublishedData.model_validate_json(path.read_text(encoding="utf-8"))
    assert data.schema_version == 3


def test_v3_round_trips_and_other_versions_are_rejected() -> None:
    data = PublishedData.model_validate(_v2_snapshot())
    assert PublishedData.model_validate(data.model_dump(mode="json")) == data
    bad = data.model_dump(mode="json") | {"schema_version": 1}
    with pytest.raises(ValidationError):
        PublishedData.model_validate(bad)
    unknown = _v2_snapshot()
    unknown["profile"] = {**unknown["profile"], "bogus": 1}  # type: ignore[dict-item]
    with pytest.raises(ValidationError):
        PublishedData.model_validate(unknown)
