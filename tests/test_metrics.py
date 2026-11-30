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


def _fake_agent_repo(root: Path) -> Path:
    (root / "docs/specs/001-a").mkdir(parents=True)
    (root / "docs/specs/002-b").mkdir()
    (root / "docs/specs/README.md").write_text("x", encoding="utf-8")
    (root / "docs/adr").mkdir()
    for i in range(3):
        (root / f"docs/adr/000{i}-x.md").write_text("x", encoding="utf-8")
    (root / "evals").mkdir()
    (root / "evals/a_cases.yaml").write_text(
        "cases:\n  - {id: one, company: Secret Co}\n  - {id: two}\n", encoding="utf-8"
    )
    (root / "evals/b_cases.yaml").write_text("cases:\n  - id: three\n", encoding="utf-8")
    (root / "evals/notes.yaml").write_text("cases: [1, 2, 3, 4]\n", encoding="utf-8")
    return root


def _fake_run(cmd: list[str], **_k: object) -> SimpleNamespace:
    if cmd[0] == "git":
        return SimpleNamespace(returncode=0, stdout="abc1234\n")
    return SimpleNamespace(returncode=0, stdout="tests/test_a.py: 4\ntests/test_b.py: 6\n")


def test_collect_agent_metrics_counts_exactly(tmp_path: Path) -> None:
    from roadmap.metrics import collect_agent_metrics

    repo = _fake_agent_repo(tmp_path)
    m = collect_agent_metrics(repo, datetime.date(2026, 11, 30), python=Path("py"), run=_fake_run)
    assert (m.tests, m.eval_cases, m.specs, m.adrs) == (10, 3, 2, 3)
    assert m.source_commit == "abc1234"
    # Counts only: no case content (company names) reaches the snapshot.
    assert "Secret" not in m.model_dump_json()


def test_collect_agent_metrics_rejects_a_non_agent_repo(tmp_path: Path) -> None:
    from roadmap.metrics import collect_agent_metrics

    with pytest.raises(MetricsError):
        collect_agent_metrics(tmp_path, datetime.date(2026, 11, 30), run=_fake_run)


def test_committed_agent_snapshot_is_valid() -> None:
    m = load_agent_metrics(ROOT / "data/agent_metrics.json")
    assert m.tests > 0 and m.specs > 0 and m.adrs > 0


class _Resp:
    def __init__(self, payload: object) -> None:
        self._body = json.dumps(payload).encode()

    def __enter__(self) -> _Resp:
        return self

    def __exit__(self, *_a: object) -> None:
        return None

    def read(self) -> bytes:
        return self._body


def test_fetch_operations_reads_total_and_oldest_run() -> None:
    from roadmap.metrics import fetch_operations

    urls: list[str] = []

    def opener(req: object, timeout: float) -> _Resp:
        url = req.full_url  # type: ignore[attr-defined]
        urls.append(url)
        assert req.get_header("Authorization") == "Bearer tok"  # type: ignore[attr-defined]
        if "page=12" in url:
            return _Resp({"workflow_runs": [{"created_at": "2026-11-27T09:01:02Z"}]})
        return _Resp({"total_count": 12, "workflow_runs": [{"created_at": "2026-11-30T09:00Z"}]})

    ops = fetch_operations("o/r", "tok", datetime.date(2026, 11, 30), opener=opener)
    assert (ops.deploys_succeeded, ops.first_deploy) == (12, datetime.date(2026, 11, 27))
    assert all("/repos/o/r/actions/workflows/publish.yml/runs?status=success" in u for u in urls)


@pytest.mark.parametrize("exc", [TimeoutError(), OSError("http 500"), KeyError("total_count")])
def test_operations_soft_fail_keeps_previous(exc: Exception) -> None:
    from roadmap.metrics import operations_or_previous
    from roadmap.models import Operations

    prev = Operations(
        deploys_succeeded=3,
        first_deploy=datetime.date(2026, 11, 27),
        fetched_at=datetime.date(2026, 11, 29),
    )

    def fetch(*_a: object) -> Operations:
        raise exc

    env = {"GITHUB_REPOSITORY": "o/r", "GITHUB_TOKEN": "tok"}
    ops, warning = operations_or_previous(prev, datetime.date(2026, 11, 30), env, fetch=fetch)
    assert ops == prev and warning and "tok" not in warning
    ops, warning = operations_or_previous(None, datetime.date(2026, 11, 30), env, fetch=fetch)
    assert ops is None and warning


def test_operations_skipped_without_token() -> None:
    from roadmap.metrics import operations_or_previous

    ops, warning = operations_or_previous(None, datetime.date(2026, 11, 30), {})
    assert ops is None and warning is None


def test_placeholder_values_formats_per_language() -> None:
    from roadmap.metrics import placeholder_values
    from roadmap.models import Delivery, Operations

    d = Delivery(
        projects_published=2,
        site_tests=246,
        agent_tests=815,
        leak_cases=81,
        leak_precision=1.0,
        leak_recall=0.975,
        agent_eval_cases=137,
        agent_specs=11,
        agent_adrs=21,
        agent_snapshot_date=datetime.date(2026, 11, 30),
        tasks_since_launch=29,
    )
    ops = Operations(
        deploys_succeeded=4,
        first_deploy=datetime.date(2026, 11, 27),
        fetched_at=datetime.date(2026, 11, 30),
    )
    v = placeholder_values(d, ops, datetime.date(2026, 11, 30))
    assert v["en"]["tests_total"] == "1,061" and v["pt"]["tests_total"] == "1.061"
    assert v["en"]["leak_precision"] == "100%" and v["pt"]["leak_recall"] == "97,5%"
    assert v["en"]["days_in_operation"] == "3" and v["en"]["deploys_succeeded"] == "4"
    from roadmap.placeholders import KEYS

    assert set(v["en"]) == KEYS
    assert "deploys_succeeded" not in placeholder_values(d, None, datetime.date(2026, 11, 30))["en"]
