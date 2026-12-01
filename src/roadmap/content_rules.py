"""Editorial rules shared by the content tests and the sheet validation."""

from __future__ import annotations

import re

# Job boards, job APIs and hiring systems are never named in public text about
# a project that has no public repository (spec derived-numbers R8, evidence-layers R6).
JOB_PLATFORMS: tuple[str, ...] = (
    "linkedin",
    "himalayas",
    "jobicy",
    "greenhouse",
    "lever",
    "ashby",
    "indeed",
    "glassdoor",
    "gupy",
    "workable",
    "remotive",
)


def find_job_platforms(text: str) -> list[str]:
    """Job platform names present in ``text`` as whole words, case-insensitive."""
    lowered = text.lower()
    return [p for p in JOB_PLATFORMS if re.search(rf"\b{re.escape(p)}\b", lowered)]
