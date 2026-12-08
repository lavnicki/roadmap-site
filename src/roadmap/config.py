"""Site configuration loaded from ``config/site.yaml``."""

from __future__ import annotations

import datetime
import re
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, field_validator

from roadmap.models import Link
from roadmap.placeholders import KEYS

_GOATCOUNTER_CODE = re.compile(r"^[a-z0-9][a-z0-9-]*$")
# A site-relative page path, e.g. ``cases/old-name.html``: no scheme, no "..", no query (ADR-41).
_SITE_PAGE = re.compile(r"^[a-z0-9][a-z0-9-]*(?:/[a-z0-9][a-z0-9-]*)*\.html$")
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
    # GoatCounter account code; empty means no visit counter (spec visit-counter, ADR-40).
    goatcounter_code: str = ""
    # Old page path -> new page path, both site-relative (spec job-triage-agent, ADR-41).
    redirects: dict[str, str] = {}

    @property
    def count_origin(self) -> str:
        return f"https://{self.goatcounter_code}.goatcounter.com" if self.goatcounter_code else ""

    @property
    def count_url(self) -> str:
        return f"{self.count_origin}/count" if self.goatcounter_code else ""

    @field_validator("goatcounter_code")
    @classmethod
    def _code_shape(cls, value: str) -> str:
        if value and not _GOATCOUNTER_CODE.match(value):
            raise ValueError("goatcounter_code: lowercase letters, digits and '-' only")
        return value

    @field_validator("headline")
    @classmethod
    def _no_arrow(cls, value: str) -> str:
        return _no_target_role(value)

    @field_validator("redirects")
    @classmethod
    def _site_pages(cls, value: dict[str, str]) -> dict[str, str]:
        for old, new in value.items():
            for path in (old, new):
                if not _SITE_PAGE.match(path):
                    raise ValueError(f"redirects: '{path}' is not a site-relative .html path")
            if old == new:
                raise ValueError(f"redirects: '{old}' points to itself")
        return value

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
