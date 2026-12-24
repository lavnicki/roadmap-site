"""Evidence behind infrastructure claims (ADR-29).

Every public ``infra`` row of the ``Publico`` tab names a file (``evidencia``) that proves it.

- Project hosted in this repository: the file must be tracked by git in the checkout; the site
  links to it.
- Project in any other repository, private or public (ADR-42): the owner runs
  ``roadmap verify-evidence`` against a local checkout, which checks the files and stores only
  ``sha256(row_id + "\n" + path)`` per row in ``data/evidence.json``. The build recomputes the
  hash from the sheet and requires a match. The claim links to the file only when the repository
  is public.

Messages name the row id only, never the path: private paths stay out of the repo and the logs.
"""

from __future__ import annotations

import datetime
import hashlib
import json
import re
import subprocess
from collections.abc import Callable, Iterable
from pathlib import Path, PurePosixPath
from typing import Any

from roadmap.models import Issue, PublicoRow

_TAB = "Publico"
_DRIVE = re.compile(r"^[A-Za-z]:")


class EvidenceError(RuntimeError):
    """``verify-evidence`` could not verify a row; the message never contains the path."""


def evidence_hash(row_id: str, path: str) -> str:
    """Hash stored for a private evidence path."""
    return hashlib.sha256(f"{row_id}\n{path}".encode()).hexdigest()


def is_safe_relpath(path: str) -> bool:
    """A forward-slash path relative to the repository root that cannot leave it."""
    if not path or path != path.strip() or "\\" in path or path.startswith("/"):
        return False
    if _DRIVE.match(path):
        return False
    return all(part not in ("", ".", "..") for part in path.split("/"))


def _public(rows: Iterable[PublicoRow], tipo: str) -> list[PublicoRow]:
    return [r for r in rows if r.publicar and r.tipo == tipo]


def _issue(row: PublicoRow, message: str) -> Issue:
    return Issue(tab=_TAB, row=row.row, rule="Q5", message=message)


def _git_tracked(repo_root: Path, path: str) -> bool:
    result = subprocess.run(
        ["git", "-C", str(repo_root), "ls-files", "--error-unmatch", "--", path],
        capture_output=True,
        check=False,
    )
    return result.returncode == 0 and (repo_root / PurePosixPath(path)).is_file()


def _norm_url(url: str | None) -> str:
    return (url or "").rstrip("/")


def hosted_here(url: str | None, repo_url: str) -> bool:
    """True when the project's repository is this one."""
    return bool(url) and _norm_url(url) == _norm_url(repo_url)


def check_public(
    rows: list[PublicoRow],
    repo_root: Path,
    repo_url: str,
    tracked: Callable[[Path, str], bool] = _git_tracked,
) -> list[Issue]:
    """Infra rows of projects hosted in this repository point to a tracked file."""
    projects = {p.id: p for p in _public(rows, "projeto")}
    issues: list[Issue] = []
    for row in _public(rows, "infra"):
        project = projects.get(row.pai or "")
        if project is None or not hosted_here(project.url, repo_url) or not row.evidencia:
            continue  # other repositories: check_snapshot; missing fields: validation (Q5)
        label = f"infra '{row.id}'"
        if not is_safe_relpath(row.evidencia):
            issues.append(
                _issue(row, f"{label}: evidence must be a relative path inside the repository")
            )
        elif not tracked(repo_root, row.evidencia):
            issues.append(
                _issue(row, f"{label}: evidence is not a tracked file in this repository")
            )
    return issues


def empty_snapshot() -> dict[str, Any]:
    return {"projects": {}}


def load_snapshot(path: Path) -> dict[str, Any]:
    """``data/evidence.json``; a missing file is an empty snapshot."""
    if not path.exists():
        return empty_snapshot()
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("projects"), dict):
        raise ValueError("evidence snapshot must be an object with a 'projects' object")
    return data


def check_snapshot(rows: list[PublicoRow], snapshot: dict[str, Any], repo_url: str) -> list[Issue]:
    """Infra rows of projects hosted in another repository have a matching verified hash."""
    projects = {p.id: p for p in _public(rows, "projeto")}
    issues: list[Issue] = []
    for row in _public(rows, "infra"):
        project = projects.get(row.pai or "")
        if project is None or hosted_here(project.url, repo_url) or not row.evidencia:
            continue
        if project.url and not project.url.startswith("https://github.com/"):
            issues.append(_issue(row, f"infra '{row.id}': evidence links need a GitHub repository"))
            continue
        verified = snapshot["projects"].get(project.id, {}).get("rows", {})
        if verified.get(row.id) != evidence_hash(row.id, row.evidencia):
            issues.append(
                _issue(
                    row,
                    f"infra '{row.id}' has no verified evidence; run roadmap verify-evidence "
                    f"--project {project.id}",
                )
            )
    return issues


def _commit(repo: Path) -> str:
    result = subprocess.run(
        ["git", "-C", str(repo), "rev-parse", "--short", "HEAD"],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        raise EvidenceError("the repository is not a git checkout")
    return result.stdout.strip()


def verify_external(
    rows: list[PublicoRow],
    project_id: str,
    repo: Path,
    snapshot: dict[str, Any],
    today: datetime.date,
    repo_url: str,
    tracked: Callable[[Path, str], bool] = _git_tracked,
) -> dict[str, Any]:
    """Check every public infra row of ``project_id`` against ``repo``; return the updated snapshot.

    Raises ``EvidenceError`` (naming row ids only) when any row cannot be verified; nothing is
    returned in that case, so the caller writes nothing.
    """
    projects = {p.id: p for p in _public(rows, "projeto")}
    project = projects.get(project_id)
    if project is None:
        raise EvidenceError(f"no public project '{project_id}'")
    if hosted_here(project.url, repo_url):
        raise EvidenceError(
            f"project '{project_id}' is hosted here; its evidence is checked at build"
        )
    root = repo.resolve()
    entries: dict[str, str] = {}
    bad: list[str] = []
    for row in _public(rows, "infra"):
        if row.pai != project_id:
            continue
        path = row.evidencia or ""
        target = (root / PurePosixPath(path)).resolve() if is_safe_relpath(path) else None
        if target is None or not target.is_relative_to(root) or not target.is_file():
            bad.append(row.id)
            continue
        if project.url and not tracked(root, path):  # the site links to it (ADR-42)
            bad.append(row.id)
            continue
        entries[row.id] = evidence_hash(row.id, path)
    if bad:
        raise EvidenceError("evidence not found for infra row(s): " + ", ".join(sorted(bad)))
    if not entries:
        raise EvidenceError(f"project '{project_id}' has no public infra rows")
    updated = {"projects": dict(snapshot.get("projects", {}))}
    updated["projects"][project_id] = {
        "generated_at": today.isoformat(),
        "source_commit": _commit(root),
        "rows": dict(sorted(entries.items())),
    }
    return updated


def dump_snapshot(snapshot: dict[str, Any], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(snapshot, sort_keys=True, ensure_ascii=False, indent=2) + "\n"
    with path.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)
