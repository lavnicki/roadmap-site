"""Data-quality checks (RNF-Q) that block publication."""

from __future__ import annotations

import datetime
import re
from collections.abc import Callable
from typing import Literal

from roadmap.content_rules import find_job_platforms
from roadmap.evidence import hosted_here, is_safe_relpath
from roadmap.models import (
    CronogramaRow,
    CronogramaTotals,
    Issue,
    ModuleRow,
    PublicoRow,
    PublishedData,
)
from roadmap.placeholders import KEYS, find_handwritten_counts, placeholders_in

_SLUG = re.compile(r"^[a-z0-9-]+$")
_PUBLICO = "Publico"
_PROFILE_IDS = ("intro-work", "intro-direction", "meta")
_FUTURE_WORDS = re.compile(
    r"\b(planned|coming soon|soon|will|upcoming|em breve|planejad\w*|futur\w*)\b", re.IGNORECASE
)
_PLATFORM_WORDS = re.compile(r"platform|plataforma|infrastructure|infraestrutura", re.IGNORECASE)
_STREAMING = re.compile(r"streaming", re.IGNORECASE)

Rule = Literal["Q1", "Q2", "Q3", "Q4", "Q5", "Q6", "Q7", "Q8"]


def check_future_dates(rows: list[CronogramaRow], today: datetime.date) -> list[Issue]:
    """Q2: a non-planned row may not be dated more than one day after ``today``."""
    limit = today + datetime.timedelta(days=1)
    return [
        Issue(
            tab="Cronograma",
            row=r.row,
            rule="Q2",
            message=f"date {r.date.isoformat()} is in the future but status is not Planned",
        )
        for r in rows
        if r.date > limit and r.status != "Planned"
    ]


def check_publico(
    rows: list[PublicoRow],
    case_ids: set[str],
    layers_enabled: bool = False,
    repo_url: str | None = None,
) -> list[Issue]:
    """Q5/Q6: uniqueness and referential integrity of the Publico tab.

    ``layers_enabled`` turns on the completeness checks of the evidence layers. ``repo_url`` is this
    repository: infra rows of a project hosted elsewhere need a case page to appear on (ADR-43).
    """
    issues: list[Issue] = []

    def add(row: PublicoRow, rule: Rule, msg: str) -> None:
        issues.append(Issue(tab=_PUBLICO, row=row.row, rule=rule, message=msg))

    competencia_ids = {r.id for r in rows if r.tipo == "competencia"}
    curso_ids = {r.id for r in rows if r.tipo == "curso"}
    public_projects = {r.id for r in rows if r.publicar and r.tipo == "projeto"}
    experience_ids = {
        r.id
        for r in rows
        if r.publicar and r.tipo == "competencia" and r.tipo_competencia == "experience"
    }
    # Projects without a public repository: their text must not name job platforms.
    private_projects = {r.id for r in rows if r.publicar and r.tipo == "projeto" and not r.url}

    pageless = {
        r.id
        for r in rows
        if repo_url and r.publicar and r.tipo == "projeto" and r.url and r.id not in case_ids
        if not hosted_here(r.url, repo_url)
    }

    seen: set[tuple[str, str]] = set()
    seen_keys: dict[str, str] = {}
    for r in rows:
        key = (r.tipo, r.id)
        if key in seen:
            add(r, "Q6", f"duplicate (tipo, id): ({r.tipo}, '{r.id}')")
        seen.add(key)
        if not _SLUG.fullmatch(r.id):
            add(r, "Q6", f"id '{r.id}' must match ^[a-z0-9-]+$")
        if r.tipo == "curso" and r.cronograma_key:
            if r.cronograma_key in seen_keys:
                add(
                    r,
                    "Q6",
                    f"cronograma_key repeated in courses '{seen_keys[r.cronograma_key]}' "
                    f"and '{r.id}'",
                )
            else:
                seen_keys[r.cronograma_key] = r.id

    for r in rows:
        if not r.publicar:
            continue
        label = f"{r.tipo} '{r.id}'"
        # ADR-22: experience or learning is sheet data, required on every public competency.
        if r.tipo == "competencia" and r.tipo_competencia is None:
            add(r, "Q5", f"{label} needs tipo_competencia (experience, practice or learning)")
        if r.tipo != "competencia" and r.tipo_competencia is not None:
            add(r, "Q5", f"{label} must leave tipo_competencia empty")
        if r.tipo != "infra":
            for col, val in (("evidencia", r.evidencia), ("aspecto", r.aspecto)):
                if val is not None:
                    add(r, "Q5", f"{label} must leave {col} empty")
        if r.tipo != "projeto" and r.demo_url is not None:
            add(r, "Q5", f"{label} must leave demo_url empty")
        if not r.nome_en.strip():
            add(r, "Q5", f"{label} has empty nome_en")
        if r.tipo in ("competencia", "projeto", "perfil") and not (r.descricao_en or "").strip():
            add(r, "Q5", f"{label} has empty descricao_en")
        if r.tipo in ("curso", "projeto"):
            if not r.competencias:
                add(r, "Q5", f"{label} has no competencias")
            for c in r.competencias:
                if c not in competencia_ids:
                    add(r, "Q5", f"{label} references unknown competencia '{c}'")
        if r.tipo == "infra" and r.pai in pageless:
            add(r, "Q5", f"{label}: projeto '{r.pai}' is hosted elsewhere, has no case file")
        if r.tipo == "projeto" and not r.url and r.id not in case_ids:
            add(r, "Q5", f"projeto '{r.id}' has no url and no case file")
        for col, val in (
            ("url", r.url),
            ("credencial_url", r.credencial_url),
            ("demo_url", r.demo_url if r.tipo == "projeto" else None),
        ):
            if val and not val.startswith("https://"):
                add(r, "Q5", f"{label} {col} must start with https://")
        if r.horas_manual_total is not None and (
            r.status_manual != "In progress" or r.horas_manual > r.horas_manual_total  # type: ignore[operator]
        ):
            add(r, "Q5", f"{label} horas_manual 'done/total' needs In progress and done <= total")
        in_progress = r.status_manual == "In progress"
        if in_progress and r.horas_manual is not None and r.horas_manual_total is None:
            add(r, "Q5", f"{label} in progress needs horas_manual as 'done/total' or empty")
        for col, text in (
            ("nome_en", r.nome_en),
            ("descricao_en", r.descricao_en),
            ("nome_pt", r.nome_pt),
            ("descricao_pt", r.descricao_pt),
        ):
            if not text:
                continue
            for key in sorted(placeholders_in(text) - KEYS):
                add(r, "Q5", f"{label} {col} has unknown placeholder {{{key}}}")
            for hit in find_handwritten_counts(text):
                add(r, "Q5", f"{label} {col} has a hand-written count '{hit}' (use a placeholder)")
        _check_layer_row(r, label, add, public_projects, experience_ids, private_projects)
        if r.tipo == "modulo":
            if r.pai is None or r.pai not in curso_ids:
                add(r, "Q5", f"modulo '{r.id}' has unknown pai '{r.pai or ''}'")
            elif not re.fullmatch(rf"{re.escape(r.pai)}-m\d+", r.id):
                add(r, "Q5", f"modulo id '{r.id}' must match '{r.pai}-m<N>'")
    if layers_enabled:
        _check_layers_complete(rows, issues)
    return issues


def _texts(r: PublicoRow, cols: tuple[str, ...]) -> list[tuple[str, str]]:
    return [(c, v) for c in cols if (v := getattr(r, c))]


def _check_layer_row(
    r: PublicoRow,
    label: str,
    add: Callable[[PublicoRow, Rule, str], None],
    public_projects: set[str],
    experience_ids: set[str],
    private_projects: set[str],
) -> None:
    """Q5 rules for the perfil, evidencia, skill and infra rows (evidence layers)."""
    names = ("nome_en", "nome_pt")
    descs = ("descricao_en", "descricao_pt")
    if r.tipo == "evidencia" and (r.pai is None or r.pai not in experience_ids):
        add(r, "Q5", f"{label} pai must be a public experience competencia")
    if r.tipo == "infra":
        if r.pai is None or r.pai not in public_projects:
            add(r, "Q5", f"{label} pai must be a public projeto")
        if r.aspecto is None:
            add(r, "Q5", f"{label} needs aspecto")
        if not r.evidencia:
            add(r, "Q5", f"{label} needs evidencia")
        elif not is_safe_relpath(r.evidencia):
            add(r, "Q5", f"{label} evidencia must be a safe relative path")
        for col, text in _texts(r, names):
            if _FUTURE_WORDS.search(text):
                add(r, "Q5", f"{label} {col} describes something planned, not built")
    if r.tipo == "perfil":
        if r.id not in _PROFILE_IDS:
            add(r, "Q5", f"{label} id must be one of {', '.join(_PROFILE_IDS)}")
        if r.id == "meta":
            for col, text in _texts(r, descs):
                if _PLATFORM_WORDS.search(text):
                    add(r, "Q5", f"{label} {col} must not mention platform or infrastructure")
    work_cols: tuple[str, ...] = ()
    if r.tipo in ("perfil", "evidencia", "skill"):
        work_cols = names + descs
    elif r.tipo == "competencia" and r.tipo_competencia == "experience":
        work_cols = descs
    for col, text in _texts(r, work_cols):
        if _STREAMING.search(text):
            add(r, "Q5", f"{label} {col} must not mention streaming")
    on_private_project = (r.tipo == "projeto" and r.id in private_projects) or (
        r.tipo == "infra" and r.pai in private_projects
    )
    if on_private_project and any(find_job_platforms(t) for _, t in _texts(r, names + descs)):
        add(r, "Q5", f"{label} names a job platform")


def _check_layers_complete(rows: list[PublicoRow], issues: list[Issue]) -> None:
    """Q5: the 21-column sheet must carry the three profile rows, evidence and skills."""
    public = [r for r in rows if r.publicar]

    def missing(row: PublicoRow | None, msg: str) -> None:
        issues.append(Issue(tab=_PUBLICO, row=row.row if row else None, rule="Q5", message=msg))

    present = {r.id for r in public if r.tipo == "perfil"}
    for pid in _PROFILE_IDS:
        if pid not in present:
            missing(None, f"perfil '{pid}' is missing or not public")
    for c in public:
        if c.tipo == "competencia" and c.tipo_competencia == "experience":
            n = sum(1 for e in public if e.tipo == "evidencia" and e.pai == c.id)
            if not 1 <= n <= 4:
                missing(c, f"competencia '{c.id}' needs 1 to 4 evidencia rows, has {n}")
    if not any(r.tipo == "skill" for r in public):
        missing(None, "no public skill row")


def check_modules_mapped(publico: list[PublicoRow], modules: list[ModuleRow]) -> list[Issue]:
    """Q5: a public modulo must point to a module number present in the modules tab."""
    numbers = {m.number for m in modules}
    issues: list[Issue] = []
    for r in publico:
        if r.tipo != "modulo" or not r.publicar or r.pai is None:
            continue
        m = re.fullmatch(rf"{re.escape(r.pai)}-m(\d+)", r.id)
        if m and int(m.group(1)) not in numbers:
            issues.append(
                Issue(
                    tab=_PUBLICO,
                    row=r.row,
                    rule="Q5",
                    message=f"modulo '{r.id}' refers to module {int(m.group(1))}, "
                    "which is not in the modules tab",
                )
            )
    return issues


def check_vanished_courses(
    publico: list[PublicoRow],
    rows: list[CronogramaRow],
    previous: PublishedData | None,
) -> list[Issue]:
    """Q5 (K3): a course with published hours whose cronograma_key no longer matches."""
    if previous is None:
        return []
    prev_hours = {c.id: c.hours_done for c in previous.courses}
    present = {r.course for r in rows}
    return [
        Issue(
            tab=_PUBLICO,
            row=p.row,
            rule="Q5",
            message=f"course '{p.id}' had published hours but its cronograma_key "
            "matches no Cronograma row",
        )
        for p in publico
        if p.tipo == "curso"
        and p.publicar
        and p.cronograma_key
        and p.status_manual is None
        and prev_hours.get(p.id, 0) > 0
        and p.cronograma_key not in present
    ]


def check_reconciliation(
    rows: list[CronogramaRow], totals: CronogramaTotals, tol: float = 0.1
) -> list[Issue]:
    """Q7: parsed hours must match the sheet's own totals (rows 1-3), before any filter.

    planned = sum of all rows (confirmed against real data, design K1), done = Done rows,
    missed = Missed rows. A mismatch means the parsing is wrong, so publication is blocked.
    """
    computed = {
        "Horas planejadas": (sum(r.hours for r in rows), totals.planned),
        "Horas concluídas": (sum(r.hours for r in rows if r.status == "Done"), totals.done),
        "Horas não feitas": (sum(r.hours for r in rows if r.status == "Missed"), totals.missed),
    }
    return [
        Issue(
            tab="Cronograma",
            row=None,
            rule="Q7",
            message=f"'{label}' is {expected:.1f} in the sheet but rows sum to {got:.1f}",
        )
        for label, (got, expected) in computed.items()
        if abs(got - expected) > tol + 1e-9
    ]
