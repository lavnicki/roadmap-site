"""Pydantic models: raw sheet data, parsed rows, validation issues and the published snapshot."""

from __future__ import annotations

import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, model_validator

Status = Literal["Done", "Planned", "Missed"]


class _Model(BaseModel):
    """Base class: immutable, rejects unknown fields."""

    model_config = ConfigDict(frozen=True, extra="forbid")


class RawSheets(_Model):
    """Raw cell values of each extracted range."""

    publico: list[list[str]]
    cronograma_totals: list[list[str]]
    cronograma_left: list[list[str]]
    cronograma_right: list[list[str]]
    modules: list[list[str]]


class Issue(_Model):
    """A validation problem found in the sheet."""

    tab: str
    row: int | None
    rule: Literal["Q1", "Q2", "Q3", "Q4", "Q5", "Q6", "Q7", "Q8", "W1"]
    message: str
    severity: Literal["error", "warning"] = "error"

    def format(self) -> str:
        """Render as ``[Q3] Cronograma row 12: message`` (row omitted when None)."""
        where = self.tab if self.row is None else f"{self.tab} row {self.row}"
        return f"[{self.rule}] {where}: {self.message}"


class CronogramaTotals(_Model):
    """Totals block of the Cronograma tab."""

    planned: float
    done: float
    missed: float


class CronogramaRow(_Model):
    """One schedule row."""

    row: int
    date: datetime.date
    course: str
    hours: float
    status: Status


class ModuleRow(_Model):
    """One module row of the Spark & Databricks tab."""

    row: int
    number: int
    status: Literal["Done", "Planned"]


class PublicoRow(_Model):
    """One row of the Publico tab."""

    row: int
    tipo: Literal[
        "competencia", "curso", "projeto", "modulo", "perfil", "evidencia", "skill", "infra"
    ]
    id: str
    publicar: bool
    ordem: int
    nome_en: str
    descricao_en: str | None
    competencias: list[str]
    provedor: str | None
    cronograma_key: str | None
    url: str | None
    credencial_url: str | None
    stack: list[str]
    pai: str | None
    status_manual: Literal["Done", "In progress"] | None
    horas_manual: float | None
    horas_manual_total: float | None = None  # In progress: 'done/total'
    nome_pt: str | None = None
    descricao_pt: str | None = None
    tipo_competencia: Literal["experience", "practice", "learning"] | None = None  # ADR-22, 28
    evidencia: str | None = None
    aspecto: Literal["where", "provisioning", "deploy", "permissions", "failure"] | None = None
    demo_url: str | None = None


class ParsedSheets(_Model):
    """Typed contents of all sheets."""

    totals: CronogramaTotals
    cronograma: list[CronogramaRow]
    modules: list[ModuleRow]
    publico: list[PublicoRow]
    layers_enabled: bool = False  # Publico header is the 21-column one


class Link(_Model):
    """A labelled external link."""

    label: str
    url: str


class Profile(_Model):
    """Public profile shown on the site."""

    name: str
    headline: str
    links: list[Link]
    intro_work: str = ""
    intro_work_pt: str | None = None
    intro_direction: str = ""
    intro_direction_pt: str | None = None
    meta: str = ""
    meta_pt: str | None = None
    skills: list[str] = []


class Bullet(_Model):
    """One evidence bullet of an experience competency."""

    text: str
    text_pt: str | None = None


class InfraClaim(_Model):
    """One published claim about how a project runs, backed by a file (ADR-29)."""

    id: str
    aspect: Literal["where", "provisioning", "deploy", "permissions", "failure"]
    text: str
    text_pt: str | None = None
    evidence_url: str | None  # GitHub blob URL for this repository; None for a private one


class Kpis(_Model):
    """Headline numbers."""

    hours_done: float
    hours_planned_total: float
    pct_plan: float
    courses_done: int
    courses_total: int
    study_start: datetime.date


class Competency(_Model):
    """A published competency with aggregated progress."""

    id: str
    name: str
    description: str
    name_pt: str | None = None
    description_pt: str | None = None
    order: int
    kind: Literal["experience", "practice", "learning"] = "learning"  # ADR-22, 28
    status: Literal["Not started", "In progress", "Done", "Planned"]
    pct: float | None  # None for experience and practice (ADR-22, 28)
    hours_done: float
    hours_planned: float
    courses: list[str]
    projects: list[str]
    evidence: list[Bullet] = []
    practice_links: list[str] = []  # practice: linked projects with public infra claims


class Module(_Model):
    """A course module."""

    id: str
    name: str
    name_pt: str | None = None
    status: Literal["Done", "Planned"]


class Course(_Model):
    """A published course."""

    id: str
    name: str
    name_pt: str | None = None
    provider: str
    competencies: list[str]
    status: Literal["Planned", "In progress", "Done"]
    hours_done: float
    hours_planned: float
    credential_url: str | None
    modules: list[Module]


class Project(_Model):
    """A published project."""

    id: str
    title: str
    title_pt: str | None = None
    description: str
    description_pt: str | None = None
    stack: list[str]
    competencies: list[str]
    repo_url: str | None
    case_path: str | None
    demo_url: str | None = None
    infra: list[InfraClaim] = []
    tests: int | None = None
    eval_cases: int | None = None


class AgentMetrics(_Model):
    """Counts-only snapshot of the private agent repo (``data/agent_metrics.json``, ADR-24)."""

    source_commit: str
    generated_at: datetime.date
    tests: int
    eval_cases: int
    specs: int
    adrs: int


class RepoMetrics(_Model):
    """Counts of a project in another public repository (ADR-44)."""

    source_commit: str
    generated_at: datetime.date
    tests: int
    adrs: int
    merged_prs: int
    findings: int | None = None  # only for a repository with a learnings/ registry
    blockers: int | None = None


class RepoMetricsSnapshot(_Model):
    """``data/repo_metrics.json``: project id -> counts."""

    projects: dict[str, RepoMetrics] = {}


class Delivery(_Model):
    """Delivery evidence shown on top; every number is derived at build time (ADR-23)."""

    site_tests: int
    agent_tests: int
    leak_cases: int
    leak_precision: float
    leak_recall: float
    agent_eval_cases: int
    agent_specs: int
    agent_adrs: int
    agent_snapshot_date: datetime.date
    repo_counts: dict[str, int] = {}  # placeholder key -> count (ADR-44)


class WeeklyPoint(_Model):
    """Cumulative done hours at the start of an ISO week."""

    week_start: datetime.date
    hours_done_cum: float


class PublishedData(_Model):
    """The snapshot stored in ``data/published.json``."""

    schema_version: Literal[3] = 3  # 3: evidence layers (ADR-28..31); a v2 snapshot still loads
    data_updated_at: datetime.date
    profile: Profile
    kpis: Kpis
    competencies: list[Competency]
    courses: list[Course]
    projects: list[Project]
    weekly: list[WeeklyPoint]
    delivery: Delivery | None = None  # always set by ``roadmap build`` (ADR-23)

    @model_validator(mode="before")
    @classmethod
    def _upgrade_v2(cls, data: Any) -> Any:
        """An old snapshot loads as v3: drop the removed keys (ADR-31), bump the version."""
        if isinstance(data, dict):
            data = {k: v for k, v in data.items() if k != "operations"}
            delivery = data.get("delivery")
            if isinstance(delivery, dict):
                known = Delivery.model_fields  # aggregates removed by ADR-31 are dropped
                data["delivery"] = {k: v for k, v in delivery.items() if k in known}
        if isinstance(data, dict) and data.get("schema_version") == 2:
            data = dict(data)
            data["schema_version"] = 3
            profile = data.get("profile")
            if isinstance(profile, dict):
                data["profile"] = {
                    k: v for k, v in profile.items() if k not in ("summary", "subtitle")
                }
        return data
