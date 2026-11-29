"""infra/scripts/plan_summary.py prints addresses and actions only (ADR-17)."""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "infra/scripts/plan_summary.py"
FIXTURE = ROOT / "tests/fixtures/plan.json"

_spec = importlib.util.spec_from_file_location("plan_summary", SCRIPT)
assert _spec and _spec.loader
plan_summary = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(plan_summary)


def test_summary_lines_and_totals() -> None:
    lines = plan_summary.summarize(json.loads(FIXTURE.read_text(encoding="utf-8")))
    assert lines == [
        "~ google_storage_bucket.tfstate",
        "+ google_service_account.tf_plan",
        '- google_project_iam_member.tf_apply["roles/viewer"]',
        "-/+ google_iam_workload_identity_pool_provider.github",
        "<= google_service_account.reader (import)",
        "Plan: 1 to import, 2 to add, 1 to change, 2 to destroy.",
    ]


def test_no_attribute_value_is_printed() -> None:
    out = subprocess.run(
        [sys.executable, str(SCRIPT), str(FIXTURE)],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    assert "SECRET-" not in out
    assert out.strip().endswith("to destroy.")


def test_empty_plan_says_no_changes() -> None:
    assert plan_summary.summarize({"resource_changes": []}) == ["No changes."]


def test_invalid_input_fails_without_echoing_it() -> None:
    result = subprocess.run(
        [sys.executable, str(SCRIPT)],
        input="not json SECRET-X",
        capture_output=True,
        text=True,
    )
    assert result.returncode == 1 and "SECRET-X" not in result.stderr + result.stdout
