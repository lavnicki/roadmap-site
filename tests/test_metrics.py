"""Derived delivery numbers (spec data-platform-positioning, ADR-23/24, T4)."""

from __future__ import annotations

import datetime
import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from roadmap.metrics import (
    MetricsError,
    build_delivery,
    count_collected_tests,
    count_tasks_since_launch,
    load_agent_metrics,
    parse_collected,
)
from roadmap.models import AgentMetrics

ROOT = Path(__file__).resolve().parents[1]

AGENT = AgentMetrics(
    source_commit="abc1234",
    generated_at=datetime.date(2026, 11, 30),
    tests=10,
    eval_cases=5,
    specs=2,
    adrs=3,
)


def test_parse_collected_summary_line() -> None:
    assert parse_collected("tests/test_a.py::test_x\n\n246 tests collected in 1.32s\n") == 246


def test_parse_collected_singular() -> None:
    assert parse_collected("1 test collected in 0.01s") == 1


def test_parse_collected_per_file_format() -> None:
    out = "tests/test_a.py: 23\ntests/sub/test_b.py: 52\n"
    assert parse_collected(out) == 75


def test_parse_collected_rejects_garbage() -> None:
    with pytest.raises(MetricsError):
        parse_collected("ERROR collecting tests/test_a.py")


def test_count_collected_tests_fails_closed_on_error_exit() -> None:
    def run(*_a: object, **_k: object) -> SimpleNamespace:
        return SimpleNamespace(returncode=2, stdout="3 tests collected")

    with pytest.raises(MetricsError):
        count_collected_tests(ROOT, run=run)


def test_count_collected_tests_uses_collect_only() -> None:
    seen: list[list[str]] = []

    def run(cmd: list[str], **_k: object) -> SimpleNamespace:
        seen.append(cmd)
        return SimpleNamespace(returncode=0, stdout="7 tests collected in 0.1s")

    assert count_collected_tests(ROOT, python="py", run=run) == 7
    assert seen == [["py", "-m", "pytest", "--collect-only", "-q"]]


def _tasks(root: Path, spec: str, text: str) -> None:
    (root / spec).mkdir(parents=True)
    (root / spec / "tasks.md").write_text(text, encoding="utf-8")


def test_tasks_since_launch_counts_only_post_launch_in_launch_spec(tmp_path: Path) -> None:
    _tasks(
        tmp_path,
        "roadmap-site",
        "- [x] **T1 a**\n- [x] **T17 launch**\n## Post-launch changes\n- [x] **T18 b**\n"
        "- [ ] **T19 c**\n",
    )
    _tasks(tmp_path, "other", "- [x] T1 a\n- [x] **T2 b**\n- [ ] T3 c\n  - [x] not a task\n")
    assert count_tasks_since_launch(tmp_path) == 3


def test_tasks_since_launch_on_this_repo_is_positive() -> None:
    assert count_tasks_since_launch(ROOT / "specs") >= 29


def test_agent_snapshot_rejects_extra_fields(tmp_path: Path) -> None:
    path = tmp_path / "agent.json"
    data = AGENT.model_dump(mode="json") | {"companies": ["x"]}
    path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ValidationError):
        load_agent_metrics(path)


def test_build_delivery_uses_the_real_leak_suite(tmp_path: Path) -> None:
    from roadmap.evals import load_cases

    _, _, cases = load_cases(ROOT / "evals/leak_cases.yaml")
    _tasks(tmp_path, "s", "- [x] T1 a\n")
    d = build_delivery(
        projects_published=2,
        site_tests=100,
        cases_path=ROOT / "evals/leak_cases.yaml",
        guardrails_path=ROOT / "config/guardrails.yaml",
        specs_dir=tmp_path,
        agent=AGENT,
    )
    assert d.leak_cases == len(cases)
    assert d.leak_precision == 1.0 and d.leak_recall == 1.0
    assert d.tests_total == 110
    assert d.eval_cases_total == len(cases) + 5
    assert d.tasks_since_launch == 1
    assert d.agent_snapshot_date == AGENT.generated_at
