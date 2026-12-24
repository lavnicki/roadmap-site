"""Numbers in text are placeholders filled at build time (ADR-25).

A text writes ``{site_tests} tests``; the build replaces ``{site_tests}`` with the derived value.
Only the keys in ``KEYS`` exist: any other ``{word}`` fails the build, so a typo never reaches the
site. ``find_handwritten_counts`` flags a number typed next to a counted noun ("200 tests").
"""

from __future__ import annotations

import re
from collections.abc import Mapping

KEYS: frozenset[str] = frozenset(
    {
        "site_tests",
        "agent_tests",
        "leak_cases",
        "agent_eval_cases",
        "leak_precision",
        "leak_recall",
        "agent_specs",
        "agent_adrs",
        "finance_tests",
        "finance_adrs",
        "finance_prs",
        "factory_tests",
        "factory_adrs",
        "factory_findings",
        "factory_blockers",
    }
)

_PLACEHOLDER = re.compile(r"\{([A-Za-z_][A-Za-z0-9_]*)\}")

# A number (digits, separators, optional "+") followed, within two words, by a counted noun.
HANDWRITTEN_COUNT = re.compile(
    r"\b\d[\d.,]*\+?\s+(?:[^\W\d_]+[\s-]+){0,2}"
    r"(?:tests|testes|cases|casos|tasks|tarefas|specs|ADRs)\b",
    re.IGNORECASE,
)


class PlaceholderError(ValueError):
    """An unknown placeholder, or a known one without a value."""


def placeholders_in(text: str) -> set[str]:
    """Every ``{word}`` in ``text``, known or not."""
    return set(_PLACEHOLDER.findall(text))


def fill(text: str, values: Mapping[str, str]) -> str:
    """Replace every ``{key}``; unknown or missing keys raise ``PlaceholderError``."""

    def sub(match: re.Match[str]) -> str:
        key = match.group(1)
        if key not in KEYS:
            raise PlaceholderError(f"unknown placeholder {{{key}}}")
        if key not in values:
            raise PlaceholderError(f"no value for placeholder {{{key}}}")
        return values[key]

    return _PLACEHOLDER.sub(sub, text)


def find_handwritten_counts(text: str) -> list[str]:
    """Hand-written counts such as ``more than 200 automated tests`` (they must be placeholders)."""
    return [m.group(0) for m in HANDWRITTEN_COUNT.finditer(text)]
