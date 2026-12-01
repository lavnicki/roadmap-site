"""Evidence behind infrastructure claims (ADR-29). Paths and ids are fictitious."""

from __future__ import annotations

import datetime
import subprocess
from pathlib import Path

import pytest

from roadmap.evidence import (
    EvidenceError,
    check_private,
    check_public,
    dump_snapshot,
    empty_snapshot,
    evidence_hash,
    is_safe_relpath,
    load_snapshot,
    verify_private,
)
from roadmap.models import PublicoRow

REPO_URL = "https://github.com/example-user/example-site"
TODAY = datetime.date(2026, 12, 1)
SECRET_PATH = "ops/very-private-dir/example.tf"


def row(tipo: str, id_: str, n: int, **kw: object) -> PublicoRow:
    base: dict[str, object] = {
        "row": n,
        "tipo": tipo,
        "id": id_,
        "publicar": True,
        "ordem": n,
        "nome_en": f"Example {id_}",
        "descricao_en": None,
        "competencias": [],
        "provedor": None,
        "cronograma_key": None,
        "url": None,
        "credencial_url": None,
        "stack": [],
        "pai": None,
        "status_manual": None,
        "horas_manual": None,
    }
    base.update(kw)
    return PublicoRow(**base)  # type: ignore[arg-type]


def site_rows(path: str) -> list[PublicoRow]:
    return [
        row("projeto", "example-site", 2, url=REPO_URL),
        row("infra", "site-deploy", 3, pai="example-site", aspecto="deploy", evidencia=path),
    ]


def private_rows(path: str) -> list[PublicoRow]:
    return [
        row("projeto", "example-agent", 2),
        row("infra", "agent-where", 3, pai="example-agent", aspecto="where", evidencia=path),
    ]


def git_repo(tmp_path: Path, files: dict[str, str], tracked: bool = True) -> Path:
    repo = tmp_path / "repo"
    repo.mkdir()
    run = lambda *a: subprocess.run(["git", "-C", str(repo), *a], check=True, capture_output=True)  # noqa: E731
    run("init", "-q")
    run("config", "user.email", "test@example.com")
    run("config", "user.name", "Test")
    for rel, text in files.items():
        target = repo / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
    if tracked:
        run("add", "-A")
    run("commit", "-q", "--allow-empty", "-m", "init")
    return repo


def messages(issues: list) -> str:
    return "\n".join(i.format() for i in issues)


@pytest.mark.parametrize(
    ("path", "ok"),
    [
        (".github/workflows/example.yml", True),
        ("infra/example.tf", True),
        ("", False),
        ("/etc/example", False),
        ("../outside.tf", False),
        ("infra/../../outside.tf", False),
        ("infra\\example.tf", False),
        ("C:/example.tf", False),
        ("infra//example.tf", False),
        ("./infra/example.tf", False),
        (" infra/example.tf", False),
    ],
)
def test_safe_relpath(path: str, ok: bool) -> None:
    assert is_safe_relpath(path) is ok


def test_public_tracked_file_passes(tmp_path: Path) -> None:
    repo = git_repo(tmp_path, {".github/workflows/example.yml": "on: push\n"})
    assert check_public(site_rows(".github/workflows/example.yml"), repo, REPO_URL + "/") == []


def test_public_missing_file_fails_without_path(tmp_path: Path) -> None:
    repo = git_repo(tmp_path, {"README.md": "x\n"})
    issues = check_public(site_rows(SECRET_PATH), repo, REPO_URL)
    assert [(i.rule, i.row) for i in issues] == [("Q5", 3)]
    assert "site-deploy" in messages(issues)
    assert SECRET_PATH not in messages(issues)


def test_public_untracked_file_fails(tmp_path: Path) -> None:
    repo = git_repo(tmp_path, {"infra/example.tf": "x\n"}, tracked=False)
    issues = check_public(site_rows("infra/example.tf"), repo, REPO_URL)
    assert "not a tracked file" in messages(issues)


def test_public_dotdot_path_fails(tmp_path: Path) -> None:
    repo = git_repo(tmp_path, {"README.md": "x\n"})
    issues = check_public(site_rows("../README.md"), repo, REPO_URL)
    assert "relative path" in messages(issues)


def test_public_external_repository_not_supported(tmp_path: Path) -> None:
    repo = git_repo(tmp_path, {"README.md": "x\n"})
    rows = site_rows("README.md")
    rows[0] = row("projeto", "example-site", 2, url="https://github.com/example-user/other")
    assert "external repositories" in messages(check_public(rows, repo, REPO_URL))


def test_public_ignores_unpublished_and_private_rows(tmp_path: Path) -> None:
    repo = git_repo(tmp_path, {"README.md": "x\n"})
    rows = site_rows("missing.tf")
    rows[1] = rows[1].model_copy(update={"publicar": False})
    assert check_public(rows + private_rows("missing.tf"), repo, REPO_URL) == []


def test_private_hash_match_mismatch_missing() -> None:
    rows = private_rows(SECRET_PATH)

    def snap(path: str) -> dict:
        return {
            "projects": {
                "example-agent": {"rows": {"agent-where": evidence_hash("agent-where", path)}}
            }
        }

    good = snap(SECRET_PATH)
    assert check_private(rows, good) == []

    stale = snap("x.tf")
    issues = check_private(rows, stale)
    assert [(i.rule, i.row) for i in issues] == [("Q5", 3)]
    assert "verify-evidence" in messages(issues)
    assert SECRET_PATH not in messages(issues)

    assert len(check_private(rows, empty_snapshot())) == 1


def test_hash_binds_row_id() -> None:
    assert evidence_hash("a", "infra/x.tf") != evidence_hash("b", "infra/x.tf")


def test_verify_private_writes_hashes_only(tmp_path: Path) -> None:
    repo = git_repo(tmp_path, {SECRET_PATH: "resource {}\n"})
    other = {"projects": {"other": {"rows": {"r": "h"}}}}
    snap = verify_private(private_rows(SECRET_PATH), "example-agent", repo, other, TODAY)
    entry = snap["projects"]["example-agent"]
    assert entry["rows"] == {"agent-where": evidence_hash("agent-where", SECRET_PATH)}
    assert entry["generated_at"] == "2026-12-01"
    assert entry["source_commit"]
    assert snap["projects"]["other"] == {"rows": {"r": "h"}}

    out = tmp_path / "data" / "evidence.json"
    dump_snapshot(snap, out)
    text = out.read_bytes().decode("utf-8")
    assert SECRET_PATH not in text and "very-private-dir" not in text
    assert "\r\n" not in text
    assert load_snapshot(out) == snap
    assert check_private(private_rows(SECRET_PATH), load_snapshot(out)) == []


@pytest.mark.parametrize("path", ["missing/example.tf", "../escape.tf", "ops"])
def test_verify_private_error_names_row_only(tmp_path: Path, path: str) -> None:
    repo = git_repo(tmp_path, {"ops/real.tf": "x\n"})
    (tmp_path / "escape.tf").write_text("x\n", encoding="utf-8")
    with pytest.raises(EvidenceError) as exc:
        verify_private(private_rows(path), "example-agent", repo, empty_snapshot(), TODAY)
    assert "agent-where" in str(exc.value)
    assert path not in str(exc.value)


def test_verify_private_rejects_public_project(tmp_path: Path) -> None:
    repo = git_repo(tmp_path, {"README.md": "x\n"})
    with pytest.raises(EvidenceError):
        verify_private(site_rows("README.md"), "example-site", repo, empty_snapshot(), TODAY)


def test_load_snapshot_missing_file_is_empty(tmp_path: Path) -> None:
    assert load_snapshot(tmp_path / "none.json") == empty_snapshot()


def test_repo_snapshot_is_valid() -> None:
    snap = load_snapshot(Path(__file__).resolve().parents[1] / "data" / "evidence.json")
    assert isinstance(snap["projects"], dict)
