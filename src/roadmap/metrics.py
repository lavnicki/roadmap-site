"""Derived delivery numbers (ADR-23, ADR-24): nothing shown on the site is typed by hand."""

from __future__ import annotations

import json
import re
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

from roadmap.evals import run_leak_evals
from roadmap.models import AgentMetrics, Delivery

Runner = Callable[..., Any]

_COLLECTED = re.compile(r"^(\d+) tests? collected", re.MULTILINE)
_PER_FILE = re.compile(r"^\S+\.py: (\d+)$", re.MULTILINE)
_DONE_TASK = re.compile(r"^- \[x\] \*{0,2}T\d+", re.MULTILINE)
_LAUNCH_SPEC = "roadmap-site"  # launch = its T17; only tasks after this heading count
_POST_LAUNCH = "## Post-launch changes"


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


def count_tasks_since_launch(specs_dir: Path) -> int:
    """Checked tasks in every ``specs/*/tasks.md``, counting the launch spec only after launch."""
    total = 0
    for path in sorted(Path(specs_dir).glob("*/tasks.md")):
        text = path.read_text(encoding="utf-8")
        if path.parent.name == _LAUNCH_SPEC:
            _, sep, after = text.partition(_POST_LAUNCH)
            text = after if sep else ""
        total += len(_DONE_TASK.findall(text))
    return total


def load_agent_metrics(path: Path) -> AgentMetrics:
    """Load the counts-only agent snapshot; unknown fields are rejected (ADR-24)."""
    return AgentMetrics.model_validate_json(Path(path).read_text(encoding="utf-8"))


def build_delivery(
    *,
    projects_published: int,
    site_tests: int,
    cases_path: Path,
    guardrails_path: Path,
    specs_dir: Path,
    agent: AgentMetrics,
) -> Delivery:
    """Assemble the delivery numbers from their sources."""
    leak_cases, precision, recall = leak_eval_scores(cases_path, guardrails_path)
    return Delivery(
        projects_published=projects_published,
        site_tests=site_tests,
        agent_tests=agent.tests,
        leak_cases=leak_cases,
        leak_precision=precision,
        leak_recall=recall,
        agent_eval_cases=agent.eval_cases,
        agent_specs=agent.specs,
        agent_adrs=agent.adrs,
        agent_snapshot_date=agent.generated_at,
        tasks_since_launch=count_tasks_since_launch(specs_dir),
    )


def dump_agent_metrics(metrics: AgentMetrics, path: Path) -> None:
    """Write the snapshot as sorted, indented JSON."""
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(
        json.dumps(metrics.model_dump(mode="json"), indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
