"""Site configuration loaded from ``config/site.yaml``."""

from __future__ import annotations

import datetime
from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict

from roadmap.models import Link


class SiteConfigPt(BaseModel):
    """Brazilian Portuguese variant of the hero copy (``pt:`` block of ``config/site.yaml``)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    headline: str
    summary: str
    languages: list[str]


class SiteConfig(BaseModel):
    """Keys of ``config/site.yaml``."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    name: str
    headline: str
    summary: str
    links: list[Link]
    start_year: int
    chart_min_weeks: int
    base_url: str
    repo_url: str
    # Decorative "platform" strip in the hero (tools used in production). Optional.
    platform: list[str] = []
    # Language lines in the hero, e.g. "English: B2 · ...". No hours, no school name (ADR-11).
    languages: list[str] = []
    # Overrides the "studying since" KPI (courses taken before the Cronograma existed).
    studying_since: datetime.date | None = None
    # Brazilian Portuguese hero copy. Optional: without it the site has no PT variant.
    pt: SiteConfigPt | None = None


def load_config(path: Path) -> SiteConfig:
    """Load and validate the site configuration from a YAML file."""
    with Path(path).open(encoding="utf-8") as fh:
        data = yaml.safe_load(fh)
    return SiteConfig.model_validate(data)
