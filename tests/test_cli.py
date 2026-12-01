from __future__ import annotations

import hashlib
import json
import re
import subprocess
from pathlib import Path

import pytest

from roadmap.cli import main

FIX = Path("tests/fixtures")
BASE = [
    "build",
    "--source",
    "fixture",
    "--config",
    str(FIX / "site.yaml"),
    "--guardrails",
    str(FIX / "guardrails.yaml"),
    "--content",
    str(FIX / "content"),
    "--today",
    "2027-02-01",
    # Fixed delivery sources, so the golden does not move with the real repo (ADR-23/24).
    "--agent-metrics",
    str(FIX / "agent_metrics.json"),
    "--specs-dir",
    str(FIX / "specs"),
    "--leak-cases",
    str(FIX / "leak_cases.yaml"),
    "--site-tests",
    "250",
    # Fictitious evidence hashes for the private fixture project (ADR-29).
    "--evidence",
    str(FIX / "evidence.json"),
]


def _args(fixture: Path, out: Path, *extra: str) -> list[str]:
    return [*BASE, "--fixture", str(fixture), "--out", str(out), *extra]


def _hashes(root: Path) -> dict[str, str]:
    return {
        p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(root.rglob("*"))
        if p.is_file()
    }


def test_golden_snapshot(tmp_path: Path) -> None:
    snap = tmp_path / "snap" / "published.json"
    assert main(_args(FIX / "valid.json", tmp_path / "dist", "--snapshot", str(snap))) == 0
    expected = (FIX / "expected_published.json").read_bytes()
    assert snap.read_bytes() == expected
    assert (tmp_path / "dist" / "index.html").exists()


def test_deterministic(tmp_path: Path) -> None:
    for name in ("a", "b"):
        assert main(_args(FIX / "valid.json", tmp_path / name)) == 0
    first = _hashes(tmp_path / "a")
    assert first and first == _hashes(tmp_path / "b")


def test_second_run_with_snapshot_is_stable(tmp_path: Path) -> None:
    snap = tmp_path / "published.json"
    argv = _args(FIX / "valid.json", tmp_path / "dist", "--snapshot", str(snap))
    assert main(argv) == 0
    first = snap.read_bytes()
    assert main(argv) == 0
    assert snap.read_bytes() == first


def test_q3_mutation_fails(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    raw = json.loads((FIX / "valid.json").read_text(encoding="utf-8"))
    raw["cronograma_right"][1][0] = "13,0"
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps(raw), encoding="utf-8")
    snap = tmp_path / "snap.json"
    assert main(_args(bad, tmp_path / "dist", "--snapshot", str(snap))) == 1
    assert "[Q3]" in capsys.readouterr().err
    assert not snap.exists()
    assert not (tmp_path / "dist").exists()


def test_forbidden_term_blocks_without_leaking(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    terms = tmp_path / "terms.txt"
    terms.write_text("Alpha\n", encoding="utf-8")
    snap = tmp_path / "snap.json"
    argv = _args(
        FIX / "valid.json",
        tmp_path / "dist",
        "--snapshot",
        str(snap),
        "--forbidden-terms-file",
        str(terms),
    )
    assert main(argv) == 1
    err = capsys.readouterr().err
    assert "[Q8]" in err
    assert "alpha" not in err.lower()
    assert not snap.exists()


def test_sheets_without_terms_or_credentials(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv("SHEET_ID", raising=False)
    monkeypatch.delenv("FORBIDDEN_TERMS", raising=False)
    argv = ["build", "--source", "sheets", "--out", str(tmp_path / "dist")]
    assert main(argv) == 2
    assert capsys.readouterr().err.strip() == "infrastructure error: KeyError"


def test_sheets_requires_terms(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    raw = (FIX / "valid.json").read_text(encoding="utf-8")
    monkeypatch.setenv("SHEET_ID", "secret-id")
    monkeypatch.delenv("FORBIDDEN_TERMS", raising=False)
    import roadmap.cli as cli
    from roadmap.extract import load_fixture

    monkeypatch.setattr(cli, "fetch_raw", lambda *_: load_fixture(FIX / "valid.json"))
    assert raw
    argv = [
        "build",
        "--source",
        "sheets",
        "--out",
        str(tmp_path / "d"),
        "--today",
        "2027-02-01",
        "--content",
        str(FIX / "content"),
    ]
    assert main(argv) == 2
    assert capsys.readouterr().err.strip() == "FORBIDDEN_TERMS not set"


def test_unparsable_snapshot_is_ignored(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    snap = tmp_path / "snap.json"
    snap.write_text("{not json secret", encoding="utf-8")
    assert main(_args(FIX / "valid.json", tmp_path / "dist", "--snapshot", str(snap))) == 0
    err = capsys.readouterr().err
    assert "warning" in err and "secret" not in err
    assert snap.read_bytes() == (FIX / "expected_published.json").read_bytes()


def test_step_summary(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    summary = tmp_path / "summary.md"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary))
    assert main(_args(FIX / "valid.json", tmp_path / "dist")) == 0
    text = summary.read_text(encoding="utf-8")
    assert "| Public courses | 3 |" in text


def test_pt_warnings_in_step_summary(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    summary = tmp_path / "summary.md"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary))
    assert main(_args(FIX / "valid.json", tmp_path / "dist")) == 0
    text = summary.read_text(encoding="utf-8")
    assert "### Missing PT translations" in text
    assert "content/about.md" in text


def test_pt_warnings_as_annotations(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)
    assert main(_args(FIX / "valid.json", tmp_path / "dist")) == 0
    err = capsys.readouterr().err
    assert "::warning::missing PT translation" in err


def test_pt_warnings_plain_without_actions(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)
    assert main(_args(FIX / "valid.json", tmp_path / "dist")) == 0
    err = capsys.readouterr().err
    assert "warning: missing PT translation" in err
    assert "::warning::" not in err


def test_delivery_kpis_on_top_and_study_numbers_in_courses(tmp_path: Path) -> None:
    # Spec derived-numbers R4/R5 (ADR-23).
    out = tmp_path / "dist"
    assert main(_args(FIX / "valid.json", out)) == 0
    html = (out / "index.html").read_text(encoding="utf-8")
    hero = html.split("</header>", 1)[0]
    kpis = dict(re.findall(r'<dt class="mono">(\w+)</dt><dd>([^<]+)</dd>', hero))
    # 250 site + 40 agent tests; 2 leak + 12 agent eval cases; operations unknown in fixtures.
    assert kpis == {"projects_published": "2", "tests_total": "290", "eval_cases_total": "14"}
    assert "plan_completion" not in html and "% of plan" not in html
    courses = html.split('id="courses"', 1)[1].split("</section>", 1)[0]
    assert "studying since" in courses and 'class="panel chart"' in courses


def test_site_tests_override_is_fixture_only(tmp_path: Path) -> None:
    args = [a if a != "fixture" else "sheets" for a in BASE] + ["--out", str(tmp_path / "d")]
    assert main(args) == 2


def test_missing_agent_snapshot_fails_closed(tmp_path: Path) -> None:
    args = _args(FIX / "valid.json", tmp_path / "dist", "--agent-metrics", str(tmp_path / "no"))
    assert main(args) == 1
    assert not (tmp_path / "dist").exists()


def test_stale_agent_snapshot_warns(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    # Fixture snapshot is dated 2027-01-20; build "today" 40+ days later.
    args = [
        a if a != "2027-02-01" else "2027-03-15" for a in _args(FIX / "valid.json", tmp_path / "d")
    ]
    assert main(args) == 0
    assert "agent metrics snapshot is 54 days old" in capsys.readouterr().err


def test_empty_evidence_snapshot_fails_the_fixture_build(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    empty = tmp_path / "evidence.json"
    empty.write_text('{"projects": {}}\n', encoding="utf-8")
    args = _args(FIX / "valid.json", tmp_path / "dist", "--evidence", str(empty))
    assert main(args) == 1
    err = capsys.readouterr().err
    assert "infra 'priv-where' has no verified evidence" in err
    assert "example_agent" not in err  # messages name row ids, never paths
    assert not (tmp_path / "dist").exists()


def test_verify_evidence_writes_hashes_only(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    repo = tmp_path / "agent"
    for rel in ("src/example_agent/handler.py", "deploy/example_agent/main.tf"):
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        (repo / rel).write_text("# example\n", encoding="utf-8")
    git = ["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@example.com"]
    for cmd in (["init", "-q"], ["add", "."], ["commit", "-q", "-m", "x"]):
        subprocess.run([*git, *cmd], check=True, capture_output=True)
    out = tmp_path / "evidence.json"
    code = main(
        [
            "verify-evidence",
            "--source",
            "fixture",
            "--fixture",
            str(FIX / "valid.json"),
            "--config",
            str(FIX / "site.yaml"),
            "--project",
            "private-proj",
            "--repo",
            str(repo),
            "--out",
            str(out),
            "--today",
            "2027-02-01",
        ]
    )
    captured = capsys.readouterr()
    assert code == 0
    written = json.loads(out.read_text(encoding="utf-8"))
    assert set(written["projects"]["private-proj"]["rows"]) == {"priv-failure", "priv-where"}
    for text in (out.read_text(encoding="utf-8"), captured.out, captured.err):
        assert "example_agent" not in text and "handler.py" not in text
    # The written snapshot satisfies the fixture build.
    args = _args(FIX / "valid.json", tmp_path / "dist", "--evidence", str(out))
    assert main(args) == 0
