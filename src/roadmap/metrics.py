"""Derived delivery numbers (ADR-23, ADR-24): nothing shown on the site is typed by hand."""

from __future__ import annotations

import datetime
import json
import re
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

from roadmap.evals import run_leak_evals
from roadmap.i18n import LANGS, fmt_int, fmt_score
from roadmap.models import AgentMetrics, Delivery, RepoMetrics, RepoMetricsSnapshot

Runner = Callable[..., Any]

_COLLECTED = re.compile(r"^(\d+) tests? collected", re.MULTILINE)
_ADR_HEADING = re.compile(r"^### (?:[A-Z]+-)?ADR-\d+", re.MULTILINE)
_MERGED_PR = re.compile(r"^Merge pull request #\d+ |\(#\d+\)$")
_FINDING_ROW = re.compile(r"^\| \d{4}-\d{2}-\d{2} \|")

# Project id -> {placeholder key: RepoMetrics field} (ADR-44).
REPO_KEYS: dict[str, dict[str, str]] = {
    "finance-app": {
        "finance_tests": "tests",
        "finance_adrs": "adrs",
        "finance_prs": "merged_prs",
    },
    "agent-factory": {
        "factory_tests": "tests",
        "factory_adrs": "adrs",
        "factory_findings": "findings",
        "factory_blockers": "blockers",
    },
}
_PER_FILE = re.compile(r"^\S+\.py: (\d+)$", re.MULTILINE)


class MetricsError(RuntimeError):
    """A derived number could not be computed; the build must not guess it."""


def parse_collected(output: str) -> int:
    """Read the test count from ``pytest --collect-only -q`` output (both pytest formats)."""
    match = _COLLECTED.search(output)
    if match:
        return int(match.group(1))
    per_file = [int(n) for n in _PER_FILE.findall(output)]
    if per_file:
        return sum(per_file)
    raise MetricsError("could not read the collected test count from pytest")


def count_collected_tests(
    root: Path, python: str | Path | None = None, run: Runner = subprocess.run
) -> int:
    """Collect (not run) the test suite in ``root`` and return how many tests it has."""
    proc = run(
        [str(python or sys.executable), "-m", "pytest", "--collect-only", "-q"],
        cwd=str(root),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if proc.returncode != 0:
        raise MetricsError(f"pytest --collect-only failed with exit code {proc.returncode}")
    return parse_collected(proc.stdout)


def leak_eval_scores(cases_path: Path, guardrails_path: Path) -> tuple[int, float, float]:
    """Number of leak cases and the measured precision and recall of the scanner."""
    result = run_leak_evals(Path(cases_path), Path(guardrails_path))
    return result.total, result.precision, result.recall


def load_agent_metrics(path: Path) -> AgentMetrics:
    """Load the counts-only agent snapshot; unknown fields are rejected (ADR-24)."""
    return AgentMetrics.model_validate_json(Path(path).read_text(encoding="utf-8"))


def build_delivery(
    *,
    site_tests: int,
    cases_path: Path,
    guardrails_path: Path,
    agent: AgentMetrics,
    repos: RepoMetricsSnapshot | None = None,
) -> Delivery:
    """Assemble the delivery numbers from their sources."""
    leak_cases, precision, recall = leak_eval_scores(cases_path, guardrails_path)
    return Delivery(
        site_tests=site_tests,
        agent_tests=agent.tests,
        leak_cases=leak_cases,
        leak_precision=precision,
        leak_recall=recall,
        agent_eval_cases=agent.eval_cases,
        agent_specs=agent.specs,
        agent_adrs=agent.adrs,
        agent_snapshot_date=agent.generated_at,
        repo_counts=repo_counts(repos) if repos else {},
    )


def load_repo_metrics(path: Path) -> RepoMetricsSnapshot:
    """Load ``data/repo_metrics.json``; a missing file is an empty snapshot (ADR-44)."""
    if not Path(path).exists():
        return RepoMetricsSnapshot()
    return RepoMetricsSnapshot.model_validate_json(Path(path).read_text(encoding="utf-8"))


def repo_counts(snapshot: RepoMetricsSnapshot) -> dict[str, int]:
    """Placeholder key -> count, only for the counts the snapshot has."""
    counts: dict[str, int] = {}
    for project, metrics in snapshot.projects.items():
        for key, field in REPO_KEYS.get(project, {}).items():
            value = getattr(metrics, field)
            if value is not None:
                counts[key] = value
    return counts


def collect_repo_metrics(
    repo: Path,
    today: datetime.date,
    python: Path | None = None,
    run: Runner = subprocess.run,
) -> RepoMetrics:
    """Count tests, ADRs, merged PRs and review findings in a local checkout (ADR-44)."""
    repo = Path(repo)

    def git(*args: str) -> str:
        proc = run(
            ["git", "-C", str(repo), *args],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
        if proc.returncode != 0 or not proc.stdout.strip():
            raise MetricsError(f"git {args[0]} failed in the project's checkout")
        return str(proc.stdout)

    designs = sorted(repo.glob("specs/*/design.md"))
    if not designs:
        raise MetricsError("the checkout has no specs/*/design.md")
    rows: list[str] | None = None
    if (repo / "learnings").is_dir():
        rows = [
            line
            for path in sorted((repo / "learnings").glob("*.md"))
            for line in path.read_text(encoding="utf-8").splitlines()
            if _FINDING_ROW.match(line)
        ]
    return RepoMetrics(
        source_commit=git("rev-parse", "--short", "HEAD").strip(),
        generated_at=today,
        tests=count_collected_tests(repo, python or default_python(repo), run=run),
        adrs=sum(len(_ADR_HEADING.findall(p.read_text(encoding="utf-8"))) for p in designs),
        merged_prs=sum(
            1
            for subject in git("log", "--first-parent", "--format=%s").splitlines()
            if _MERGED_PR.search(subject)
        ),
        findings=None if rows is None else len(rows),
        blockers=None if rows is None else sum("| blocker |" in r for r in rows),
    )


def dump_repo_metrics(project: str, metrics: RepoMetrics, path: Path) -> None:
    """Replace one project's entry and keep the others."""
    snapshot = load_repo_metrics(path)
    projects = dict(snapshot.projects) | {project: metrics}
    data = RepoMetricsSnapshot(projects=dict(sorted(projects.items())))
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(
        json.dumps(data.model_dump(mode="json", exclude_none=True), indent=2, sort_keys=True)
        + "\n",
        encoding="utf-8",
        newline="\n",
    )


def default_python(repo: Path) -> Path:
    """The repo's virtualenv interpreter (Windows or POSIX layout)."""
    win = Path(repo) / ".venv" / "Scripts" / "python.exe"
    return win if win.is_file() else Path(repo) / ".venv" / "bin" / "python"


def count_eval_cases(evals_dir: Path) -> int:
    """Sum of ``len(cases)`` over ``evals/*_cases.yaml``; only the count leaves the repo."""
    import yaml

    total = 0
    for path in sorted(Path(evals_dir).glob("*_cases.yaml")):
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        cases = data.get("cases") if isinstance(data, dict) else None
        if not isinstance(cases, list):
            raise MetricsError(f"{path.name} has no 'cases' list")
        total += len(cases)
    return total


def collect_agent_metrics(
    repo: Path,
    today: datetime.date,
    python: Path | None = None,
    run: Runner = subprocess.run,
) -> AgentMetrics:
    """Count tests, eval cases, specs and ADRs in a local checkout of the agent repo (ADR-24)."""
    repo = Path(repo)
    commit = run(
        ["git", "-C", str(repo), "rev-parse", "--short", "HEAD"],
        capture_output=True,
        text=True,
        check=False,
    )
    if commit.returncode != 0 or not commit.stdout.strip():
        raise MetricsError("could not read the agent repo's HEAD commit")
    specs_dir, adr_dir = repo / "docs" / "specs", repo / "docs" / "adr"
    if not specs_dir.is_dir() or not adr_dir.is_dir():
        raise MetricsError("agent repo has no docs/specs or docs/adr")
    return AgentMetrics(
        source_commit=commit.stdout.strip(),
        generated_at=today,
        tests=count_collected_tests(repo, python or default_python(repo), run=run),
        eval_cases=count_eval_cases(repo / "evals"),
        specs=sum(1 for p in specs_dir.iterdir() if p.is_dir()),
        adrs=sum(1 for _ in adr_dir.glob("*.md")),
    )


def dump_agent_metrics(metrics: AgentMetrics, path: Path) -> None:
    """Write the snapshot as sorted, indented JSON."""
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(
        json.dumps(metrics.model_dump(mode="json"), indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
        newline="\n",
    )


def placeholder_values(delivery: Delivery) -> dict[str, dict[str, str]]:
    """Formatted value of every placeholder key, per language (ADR-25)."""
    counts = {
        "site_tests": delivery.site_tests,
        "agent_tests": delivery.agent_tests,
        "leak_cases": delivery.leak_cases,
        "agent_eval_cases": delivery.agent_eval_cases,
        "agent_specs": delivery.agent_specs,
        "agent_adrs": delivery.agent_adrs,
        **delivery.repo_counts,
    }
    out: dict[str, dict[str, str]] = {}
    for lang in LANGS:
        values = {k: fmt_int(v, lang) for k, v in counts.items()}
        values["leak_precision"] = fmt_score(delivery.leak_precision, lang)
        values["leak_recall"] = fmt_score(delivery.leak_recall, lang)
        out[lang] = values
    return out
