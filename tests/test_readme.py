"""The README's local-build command works as written (evidence-layers T20)."""

from __future__ import annotations

import os
import shlex
from pathlib import Path

import pytest

from roadmap.cli import main

ROOT = Path(__file__).resolve().parents[1]
README = (ROOT / "README.md").read_text(encoding="utf-8")


def _fixture_command() -> list[str]:
    prefix = "roadmap build --source fixture"
    lines = [line for line in README.splitlines() if line.startswith(prefix)]
    assert len(lines) == 1, "README must have exactly one fixture build command"
    return shlex.split(lines[0])[1:]  # drop the program name


def test_readme_links_the_live_site() -> None:
    assert "https://lavnicki.github.io/roadmap-site/" in README


def test_readme_fixture_build_runs(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    argv = _fixture_command()
    out = argv.index("--out") + 1
    argv[out] = str(tmp_path / "dist")
    monkeypatch.chdir(ROOT)
    for name in ("SHEET_ID", "FORBIDDEN_TERMS"):
        monkeypatch.delenv(name, raising=False)
    assert main(argv) == 0
    assert (tmp_path / "dist/index.html").is_file()
    assert os.listdir(tmp_path / "dist/cases")
