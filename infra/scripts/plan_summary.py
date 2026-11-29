"""Summarize a Terraform plan without leaking identifiers (ADR-17).

Reads ``terraform show -json <planfile>`` from stdin (or a file given as the only argument) and
prints one line per resource change, ``<symbol> <address>``, then a totals line. Only resource
addresses and actions are printed: attribute values (project ids, emails, provider names) never
are, because CI logs and PR comments of this public repository are public.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

SYMBOLS = {
    ("create",): "+",
    ("update",): "~",
    ("delete",): "-",
    ("delete", "create"): "-/+",
    ("create", "delete"): "+/-",
}


def summarize(plan: dict[str, Any]) -> list[str]:
    """Return the summary lines for a ``terraform show -json`` plan document."""
    lines: list[str] = []
    add = change = destroy = imported = 0
    for rc in plan.get("resource_changes", []):
        address = str(rc.get("address", "?"))
        change_doc = rc.get("change", {})
        actions = tuple(change_doc.get("actions", []))
        importing = "importing" in change_doc
        if importing:
            imported += 1
        symbol = SYMBOLS.get(actions)
        if symbol is None:
            if importing:
                lines.append(f"<= {address} (import)")
            continue  # no-op / read
        lines.append(f"{symbol} {address}" + (" (import)" if importing else ""))
        add += "create" in actions
        change += actions == ("update",)
        destroy += "delete" in actions
    totals = f"Plan: {add} to add, {change} to change, {destroy} to destroy."
    if imported:
        totals = totals.replace("Plan: ", f"Plan: {imported} to import, ")
    if not lines:
        return ["No changes."]
    return [*lines, totals]


def main(argv: list[str]) -> int:
    raw = Path(argv[0]).read_text(encoding="utf-8") if argv else sys.stdin.read()
    try:
        plan = json.loads(raw)
    except json.JSONDecodeError:
        print("plan summary: input is not a terraform JSON plan", file=sys.stderr)
        return 1
    print("\n".join(summarize(plan)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
