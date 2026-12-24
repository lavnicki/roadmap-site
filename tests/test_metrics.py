"""Derived delivery numbers (spec derived-numbers, ADR-23/24, T4)."""

from __future__ import annotations

import datetime
import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from roadmap.metrics import (
    REPO_KEYS,
    MetricsError,
    build_delivery,
    collect_repo_metrics,
    count_collected_tests,
    dump_repo_metrics,
    load_agent_metrics,
    load_repo_metrics,
    parse_collected,
    repo_counts,
)
from roadmap.models import AgentMetrics, RepoMetrics, RepoMetricsSnapshot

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


def test_agent_snapshot_rejects_extra_fields(tmp_path: Path) -> None:
    path = tmp_path / "agent.json"
    data = AGENT.model_dump(mode="json") | {"companies": ["x"]}
    path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ValidationError):
        load_agent_metrics(path)


def test_build_delivery_uses_the_real_leak_suite() -> None:
    from roadmap.evals import load_cases

    _, _, cases = load_cases(ROOT / "evals/leak_cases.yaml")
    d = build_delivery(
        site_tests=100,
        cases_path=ROOT / "evals/leak_cases.yaml",
        guardrails_path=ROOT / "config/guardrails.yaml",
        agent=AGENT,
    )
    assert d.leak_cases == len(cases)
    assert d.leak_precision == 1.0 and d.leak_recall == 1.0
    assert (d.site_tests, d.agent_tests, d.agent_eval_cases) == (100, 10, 5)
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


def test_placeholder_values_formats_per_language() -> None:
    from roadmap.metrics import placeholder_values
    from roadmap.models import Delivery
    from roadmap.placeholders import KEYS

    d = Delivery(
        site_tests=1246,
        agent_tests=815,
        leak_cases=81,
        leak_precision=1.0,
        leak_recall=0.975,
        agent_eval_cases=137,
        agent_specs=11,
        agent_adrs=21,
        agent_snapshot_date=datetime.date(2026, 11, 30),
        repo_counts={k: 1200 for fields in REPO_KEYS.values() for k in fields},
    )
    v = placeholder_values(d)
    assert v["en"]["finance_tests"] == "1,200" and v["pt"]["factory_findings"] == "1.200"
    assert v["en"]["site_tests"] == "1,246" and v["pt"]["site_tests"] == "1.246"
    assert v["en"]["leak_precision"] == "100%" and v["pt"]["leak_recall"] == "97,5%"
    assert set(v["en"]) == KEYS == set(v["pt"])


# --- other public repositories (ADR-44): fictitious checkouts only ---

FINDINGS = """# Findings

| Data | Projeto | Achado | Severidade |
|---|---|---|---|
| 2026-12-13 | example | text | blocker |
| 2026-12-14 | example | text about a blocker | minor |
"""


def _checkout(tmp_path: Path, learnings: bool = True) -> Path:
    repo = tmp_path / "repo"
    (repo / "specs/example").mkdir(parents=True)
    (repo / "specs/example/design.md").write_text(
        "## ADRs\n\n### ADR-01: a\n\n### F-ADR-02: b\n\nSee ADR-01.\n", encoding="utf-8"
    )
    if learnings:
        (repo / "learnings").mkdir()
        (repo / "learnings/2026-12.md").write_text(FINDINGS, encoding="utf-8")
    return repo


def _runner(log: str, collected: str = "7 tests collected in 0.1s") -> object:
    def run(cmd: list[str], **_k: object) -> SimpleNamespace:
        if "pytest" in cmd:
            return SimpleNamespace(returncode=0, stdout=collected)
        return SimpleNamespace(returncode=0, stdout="abc1234\n" if "rev-parse" in cmd else log)

    return run


def test_collect_repo_metrics_counts(tmp_path: Path) -> None:
    log = "Merge pull request #12 from a/b\nfeat: x (#13)\nfix: mentions #14 only\n"
    m = collect_repo_metrics(_checkout(tmp_path), datetime.date(2026, 12, 24), run=_runner(log))
    assert (m.tests, m.adrs, m.merged_prs, m.findings, m.blockers) == (7, 2, 2, 2, 1)
    assert m.source_commit == "abc1234"


def test_collect_repo_metrics_without_learnings(tmp_path: Path) -> None:
    repo = _checkout(tmp_path, learnings=False)
    m = collect_repo_metrics(repo, datetime.date(2026, 12, 24), run=_runner("x\n"))
    assert m.findings is None and m.blockers is None and m.merged_prs == 0


def test_collect_repo_metrics_needs_specs_and_git(tmp_path: Path) -> None:
    with pytest.raises(MetricsError, match="design.md"):
        collect_repo_metrics(tmp_path, datetime.date(2026, 12, 24), run=_runner("x\n"))

    def broken(*_a: object, **_k: object) -> SimpleNamespace:
        return SimpleNamespace(returncode=128, stdout="")

    with pytest.raises(MetricsError, match="git"):
        collect_repo_metrics(_checkout(tmp_path), datetime.date(2026, 12, 24), run=broken)


def test_repo_metrics_round_trip_keeps_other_projects(tmp_path: Path) -> None:
    path = tmp_path / "data/repo_metrics.json"
    assert load_repo_metrics(path) == RepoMetricsSnapshot()
    day = datetime.date(2026, 12, 24)
    app = RepoMetrics(source_commit="abc1234", generated_at=day, tests=9, adrs=2, merged_prs=3)
    dump_repo_metrics("finance-app", app, path)
    dump_repo_metrics("agent-factory", app.model_copy(update={"findings": 5, "blockers": 1}), path)
    snapshot = load_repo_metrics(path)
    assert snapshot.projects["finance-app"] == app
    counts = repo_counts(snapshot)
    assert counts["finance_prs"] == 3 and counts["factory_blockers"] == 1
    # A count the snapshot does not have is left out, so its placeholder fails the build.
    assert "factory_findings" not in repo_counts(
        RepoMetricsSnapshot(projects={"agent-factory": app})
    )


def test_committed_repo_snapshot_is_valid() -> None:
    counts = repo_counts(load_repo_metrics(ROOT / "data/repo_metrics.json"))
    assert set(counts) == {k for fields in REPO_KEYS.values() for k in fields}
    assert all(v > 0 for v in counts.values())
