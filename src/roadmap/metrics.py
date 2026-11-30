"""Derived delivery numbers (ADR-23, ADR-24): nothing shown on the site is typed by hand."""

from __future__ import annotations

import datetime
import json
import re
import subprocess
import sys
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

from roadmap.evals import run_leak_evals
from roadmap.i18n import LANGS, fmt_int, fmt_score
from roadmap.models import AgentMetrics, Delivery, Operations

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


_API = "https://api.github.com"
_WORKFLOW = "publish.yml"


def _get_json(url: str, token: str, opener: Callable[..., Any]) -> dict[str, Any]:
    import urllib.request

    req = urllib.request.Request(
        url,
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {token}",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "roadmap-build",
        },
    )
    with opener(req, timeout=10) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    if not isinstance(data, dict):
        raise MetricsError("unexpected API response")
    return data


def fetch_operations(
    repo: str, token: str, today: datetime.date, opener: Callable[..., Any] | None = None
) -> Operations:
    """Successful publish runs and the date of the first one, from the Actions API (ADR-26).

    Only two numbers and a date leave this function; the token is never logged.
    """
    if opener is None:
        import urllib.request

        opener = urllib.request.urlopen
    base = f"{_API}/repos/{repo}/actions/workflows/{_WORKFLOW}/runs?status=success&per_page=1"
    total = int(_get_json(base, token, opener)["total_count"])
    if total < 1:
        raise MetricsError("no successful publish run yet")
    oldest = _get_json(f"{base}&page={total}", token, opener)["workflow_runs"][0]["created_at"]
    return Operations(
        deploys_succeeded=total,
        first_deploy=datetime.date.fromisoformat(str(oldest)[:10]),
        fetched_at=today,
    )


def operations_or_previous(
    previous: Operations | None,
    today: datetime.date,
    env: Mapping[str, str],
    fetch: Callable[..., Operations] = fetch_operations,
) -> tuple[Operations | None, str | None]:
    """Fresh operations, else the previous ones with a warning (soft-fail, ADR-26)."""
    repo, token = env.get("GITHUB_REPOSITORY"), env.get("GITHUB_TOKEN")
    if not repo or not token:
        return previous, None
    try:
        return fetch(repo, token, today), None
    except Exception:  # noqa: BLE001 - display data must never block a valid release
        return previous, "operations: GitHub API unavailable, kept previous values"


def days_in_operation(operations: Operations, today: datetime.date) -> int:
    """Whole days since the first successful publish run (0 on the first day)."""
    return max(0, (today - operations.first_deploy).days)


def placeholder_values(
    delivery: Delivery, operations: Operations | None, today: datetime.date
) -> dict[str, dict[str, str]]:
    """Formatted value of every placeholder key, per language (ADR-25).

    Operations keys exist only when operations are known, so text that needs them fails closed.
    """
    counts = {
        "projects_published": delivery.projects_published,
        "site_tests": delivery.site_tests,
        "agent_tests": delivery.agent_tests,
        "tests_total": delivery.tests_total,
        "leak_cases": delivery.leak_cases,
        "agent_eval_cases": delivery.agent_eval_cases,
        "eval_cases_total": delivery.eval_cases_total,
        "tasks_since_launch": delivery.tasks_since_launch,
        "agent_specs": delivery.agent_specs,
        "agent_adrs": delivery.agent_adrs,
    }
    if operations is not None:
        counts["deploys_succeeded"] = operations.deploys_succeeded
        counts["days_in_operation"] = days_in_operation(operations, today)
    out: dict[str, dict[str, str]] = {}
    for lang in LANGS:
        values = {k: fmt_int(v, lang) for k, v in counts.items()}
        values["leak_precision"] = fmt_score(delivery.leak_precision, lang)
        values["leak_recall"] = fmt_score(delivery.leak_recall, lang)
        out[lang] = values
    return out
