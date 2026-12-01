"""Site configuration loaded from ``config/site.yaml``."""

from __future__ import annotations

import datetime
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, field_validator

from roadmap.models import Link
from roadmap.placeholders import KEYS

_FORBIDDEN_HEADLINE = ("platform", "plataforma", "infrastructure", "infraestrutura")


def _no_target_role(value: str) -> str:
    """The headline states the current role, never a move to another one (spec R1)."""
    if "→" in value or "->" in value:
        raise ValueError("headline must not point to another role ('→')")
    lowered = value.lower()
    for word in _FORBIDDEN_HEADLINE:
        if word in lowered:
            raise ValueError(f"headline must not contain '{word}'")
    return value


class SiteConfigPt(BaseModel):
    """Brazilian Portuguese variant of the hero copy (``pt:`` block of ``config/site.yaml``)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    headline: str
    languages: list[str]

    @field_validator("headline")
    @classmethod
    def _no_arrow(cls, value: str) -> str:
        return _no_target_role(value)


class SiteConfig(BaseModel):
    """Keys of ``config/site.yaml``."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    name: str
    headline: str
    links: list[Link]
    start_year: int
    chart_min_weeks: int
    base_url: str
    repo_url: str
    # Language lines in the hero, e.g. "English: B2 · ...". No hours, no school name (ADR-11).
    languages: list[str] = []
    # Overrides the "studying since" KPI (courses taken before the Cronograma existed).
    studying_since: datetime.date | None = None
    # Brazilian Portuguese hero copy. Optional: without it the site has no PT variant.
    pt: SiteConfigPt | None = None
    # Per-project counts shown in the project card: project id -> {tests|evals: placeholder key}.
    project_metrics: dict[str, dict[Literal["tests", "evals"], str]] = {}

    @field_validator("headline")
    @classmethod
    def _no_arrow(cls, value: str) -> str:
        return _no_target_role(value)

    @field_validator("project_metrics")
    @classmethod
    def _known_keys(
        cls, value: dict[str, dict[Literal["tests", "evals"], str]]
    ) -> dict[str, dict[Literal["tests", "evals"], str]]:
        for project, mapping in value.items():
            for key in mapping.values():
                if key not in KEYS:
                    raise ValueError(f"project_metrics[{project}]: unknown placeholder '{key}'")
        return value


def load_config(path: Path) -> SiteConfig:
    """Load and validate the site configuration from a YAML file."""
    with Path(path).open(encoding="utf-8") as fh:
        data = yaml.safe_load(fh)
    return SiteConfig.model_validate(data)
