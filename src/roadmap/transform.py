"""Allowlist filtering and progress calculations (R1-R4, R8; design "Calculation rules", ADR-08).

Input is already validated (T5-T7). Anything not reachable from a public competency is dropped.
"""

from __future__ import annotations

import datetime
import re
from collections import defaultdict

from roadmap.config import SiteConfig
from roadmap.models import (
    Bullet,
    Competency,
    Course,
    CronogramaRow,
    Delivery,
    InfraClaim,
    Issue,
    Kpis,
    Module,
    Operations,
    ParsedSheets,
    Profile,
    Project,
    PublicoRow,
    PublishedData,
    WeeklyPoint,
)


def _r1(x: float) -> float:
    return round(x + 0.0, 1)


def _sort_key(row: PublicoRow) -> tuple[int, str]:
    return (row.ordem, row.id)


def _pct(done: float, planned: float) -> float | None:
    return _r1(100 * done / planned) if planned > 0 else None


def _course_status(done: float, planned_left: float) -> str:
    if done > 0 and planned_left > 0:
        return "In progress"
    if planned_left == 0 and done > 0:
        return "Done"
    return "Planned"


def _competency_status(
    done: float, planned: float, course_statuses: list[str], has_projects: bool
) -> str:
    """Hours come from courses; started courses and public projects count as progress (R1)."""
    if course_statuses and all(s == "Done" for s in course_statuses) and done >= planned:
        return "Done"
    if done > 0 or has_projects or any(s != "Planned" for s in course_statuses):
        return "In progress"
    if planned <= 0:
        return "Planned"
    return "Not started"


_ASPECT_ORDER = {
    a: i for i, a in enumerate(("where", "provisioning", "deploy", "permissions", "failure"))
}


def _perfil(by_tipo: dict[str, list[PublicoRow]], row_id: str, field: str) -> str | None:
    for row in by_tipo["perfil"]:
        if row.id == row_id:
            return getattr(row, field)
    return None


def _project_count(
    config: SiteConfig, delivery: Delivery | None, project_id: str, which: str
) -> int | None:
    """Per-project count named by ``config.project_metrics`` (ADR-31); None when unmapped."""
    key = config.project_metrics.get(project_id, {}).get(which)  # type: ignore[call-overload]
    if delivery is None or key is None:
        return None
    value = getattr(delivery, key, None)
    return int(value) if value is not None else None


def _infra_claims(
    rows: list[PublicoRow], project: PublicoRow, config: SiteConfig
) -> list[InfraClaim]:
    """Public infra rows of one project, by aspect then ``ordem``; link only for this repository."""
    own = [r for r in rows if r.pai == project.id and r.aspecto is not None]
    own.sort(key=lambda r: (_ASPECT_ORDER[r.aspecto or "where"], r.ordem, r.id))
    repo = config.repo_url.rstrip("/")
    here = project.url is not None and project.url.rstrip("/") == repo
    return [
        InfraClaim(
            id=r.id,
            aspect=r.aspecto,  # type: ignore[arg-type]
            text=r.nome_en,
            text_pt=r.nome_pt,
            evidence_url=f"{repo}/blob/main/{r.evidencia}" if here and r.evidencia else None,
        )
        for r in own
    ]


def _week_start(d: datetime.date) -> datetime.date:
    return d - datetime.timedelta(days=d.weekday())


def _weekly(rows: list[CronogramaRow], min_weeks: int) -> list[WeeklyPoint]:
    done = [r for r in rows if r.status == "Done"]
    if not done:
        return []
    per_week: dict[datetime.date, float] = defaultdict(float)
    for r in done:
        per_week[_week_start(r.date)] += r.hours
    first, last = min(per_week), max(per_week)
    n_weeks = (last - first).days // 7 + 1
    if n_weeks < min_weeks:
        return []
    points: list[WeeklyPoint] = []
    cum = 0.0
    for i in range(n_weeks):
        week = first + datetime.timedelta(weeks=i)
        cum += per_week.get(week, 0.0)
        points.append(WeeklyPoint(week_start=week, hours_done_cum=_r1(cum)))
    return points


def build_published(
    parsed: ParsedSheets,
    config: SiteConfig,
    case_ids: set[str],
    today: datetime.date,
    previous: PublishedData | None,
    min_weeks: int,
    delivery: Delivery | None = None,
    operations: Operations | None = None,
) -> PublishedData:
    """Build the public snapshot from validated sheets."""
    by_tipo: dict[str, list[PublicoRow]] = defaultdict(list)
    for row in parsed.publico:
        if row.publicar:
            by_tipo[row.tipo].append(row)

    comps = sorted(by_tipo["competencia"], key=_sort_key)
    comp_ids = {c.id for c in comps}

    def public_comps(row: PublicoRow) -> list[str]:
        return [c for c in row.competencias if c in comp_ids]

    courses_rows = sorted((c for c in by_tipo["curso"] if public_comps(c)), key=_sort_key)
    projects_rows = sorted((p for p in by_tipo["projeto"] if public_comps(p)), key=_sort_key)
    course_ids = {c.id for c in courses_rows}

    # Public Cronograma rows: course text matches the cronograma_key of a public course.
    # Missed rows never count (ADR-08).
    key_to_course = {c.cronograma_key: c.id for c in courses_rows if c.cronograma_key}
    public_rows = [
        r for r in parsed.cronograma if r.course in key_to_course and r.status != "Missed"
    ]
    done_by: dict[str, float] = defaultdict(float)
    todo_by: dict[str, float] = defaultdict(float)
    for r in public_rows:
        cid = key_to_course[r.course]
        if r.status == "Done":
            done_by[cid] += r.hours
        else:
            todo_by[cid] += r.hours

    # Modules: id "<pai>-m<N>", status from the module tab.
    module_status = {m.number: m.status for m in parsed.modules}
    modules_by_course: dict[str, list[Module]] = defaultdict(list)
    for m in sorted(by_tipo["modulo"], key=_sort_key):
        if m.pai not in course_ids:
            continue
        match = re.fullmatch(rf"{re.escape(m.pai)}-m(\d+)", m.id)
        if not match or int(match.group(1)) not in module_status:
            continue
        modules_by_course[m.pai].append(
            Module(
                id=m.id,
                name=m.nome_en,
                name_pt=m.nome_pt,
                status=module_status[int(match.group(1))],
            )
        )

    courses: list[Course] = []
    for c in courses_rows:
        if c.status_manual is not None:
            # Courses tracked outside the Cronograma. Done: total hours (optional).
            # In progress: "done/total" (optional).
            done = c.horas_manual or 0.0
            planned = c.horas_manual_total if c.horas_manual_total is not None else done
            status = c.status_manual
        else:
            done = done_by.get(c.id, 0.0)
            planned = done + todo_by.get(c.id, 0.0)
            status = _course_status(done, todo_by.get(c.id, 0.0))
        courses.append(
            Course(
                id=c.id,
                name=c.nome_en,
                name_pt=c.nome_pt,
                provider=c.provedor or "",
                competencies=public_comps(c),
                status=status,  # type: ignore[arg-type]
                hours_done=_r1(done),
                hours_planned=_r1(planned),
                credential_url=c.credencial_url,
                modules=modules_by_course.get(c.id, []),
            )
        )

    infra_rows = sorted(by_tipo["infra"], key=_sort_key)
    projects = [
        Project(
            id=p.id,
            title=p.nome_en,
            title_pt=p.nome_pt,
            description=p.descricao_en or "",
            description_pt=p.descricao_pt,
            stack=p.stack,
            competencies=public_comps(p),
            repo_url=p.url,
            case_path=f"cases/{p.id}.html" if p.url is None and p.id in case_ids else None,
            demo_url=p.demo_url,
            infra=_infra_claims(infra_rows, p, config),
            tests=_project_count(config, delivery, p.id, "tests"),
            eval_cases=_project_count(config, delivery, p.id, "evals"),
        )
        for p in projects_rows
    ]

    with_infra = {p.id for p in projects if p.infra}
    evidence_rows = sorted(by_tipo["evidencia"], key=_sort_key)
    competencies: list[Competency] = []
    for comp in comps:
        linked = [c for c in courses if comp.id in c.competencies]
        done = sum(c.hours_done for c in linked)
        planned = sum(c.hours_planned for c in linked)
        linked_projects = [p.id for p in projects if comp.id in p.competencies]
        kind = comp.tipo_competencia or "learning"  # validation requires it when public
        competencies.append(
            Competency(
                id=comp.id,
                name=comp.nome_en,
                description=comp.descricao_en or "",
                name_pt=comp.nome_pt,
                description_pt=comp.descricao_pt,
                order=comp.ordem,
                kind=kind,
                status=_competency_status(
                    done, planned, [c.status for c in linked], bool(linked_projects)
                ),  # type: ignore[arg-type]
                # ADR-22, 28: only learning shows a percentage.
                pct=None if kind in ("experience", "practice") else _pct(done, planned),
                hours_done=_r1(done),
                hours_planned=_r1(planned),
                courses=[c.id for c in linked],
                projects=linked_projects,
                evidence=[
                    Bullet(text=e.nome_en, text_pt=e.nome_pt)
                    for e in evidence_rows
                    if e.pai == comp.id
                ],
                practice_links=(
                    [p for p in linked_projects if p in with_infra] if kind == "practice" else []
                ),
            )
        )

    # KPIs over distinct public courses (a course in two competencies counts once).
    total_done = sum(c.hours_done for c in courses)
    total_planned = sum(c.hours_planned for c in courses)
    done_dates = [r.date for r in public_rows if r.status == "Done"]
    any_dates = [r.date for r in public_rows]
    kpis = Kpis(
        hours_done=_r1(total_done),
        hours_planned_total=_r1(total_planned),
        pct_plan=_pct(total_done, total_planned) or 0.0,
        courses_done=sum(1 for c in courses if c.status == "Done"),
        courses_total=len(courses),
        study_start=config.studying_since or min(done_dates or any_dates or [today]),
    )

    candidate = PublishedData(
        data_updated_at=today,
        profile=Profile(
            name=config.name,
            headline=config.headline,
            links=config.links,
            intro_work=_perfil(by_tipo, "intro-work", "descricao_en") or "",
            intro_work_pt=_perfil(by_tipo, "intro-work", "descricao_pt"),
            intro_direction=_perfil(by_tipo, "intro-direction", "descricao_en") or "",
            intro_direction_pt=_perfil(by_tipo, "intro-direction", "descricao_pt"),
            meta=_perfil(by_tipo, "meta", "descricao_en") or "",
            meta_pt=_perfil(by_tipo, "meta", "descricao_pt"),
            skills=[r.nome_en for r in sorted(by_tipo["skill"], key=_sort_key)],
        ),
        kpis=kpis,
        competencies=competencies,
        courses=courses,
        projects=projects,
        weekly=_weekly(public_rows, min_weeks),
        delivery=delivery,
        operations=operations,
    )
    # ADR-07: keep the previous date when the published content did not change.
    # Operations change every day and are not content (ADR-26).
    if previous is not None:
        exclude = {"data_updated_at", "operations"}
        if previous.model_dump(exclude=exclude) == candidate.model_dump(exclude=exclude):
            return candidate.model_copy(update={"data_updated_at": previous.data_updated_at})
    return candidate


def missing_pt_warnings(data: PublishedData) -> list[Issue]:
    """ADR-21: one warning per published field whose PT text is missing but EN is set.

    Warnings never fail validation or the build; render falls back to EN.
    """
    rows: list[tuple[str, str, list[tuple[str, str, str | None]]]] = []
    for c in data.competencies:
        rows.append(
            (
                "competencia",
                c.id,
                [
                    ("name_pt", c.name, c.name_pt),
                    ("description_pt", c.description, c.description_pt),
                ],
            )
        )
    for co in data.courses:
        rows.append(("curso", co.id, [("name_pt", co.name, co.name_pt)]))
        for m in co.modules:
            rows.append(("modulo", m.id, [("name_pt", m.name, m.name_pt)]))
    for p in data.projects:
        rows.append(
            (
                "projeto",
                p.id,
                [
                    ("title_pt", p.title, p.title_pt),
                    ("description_pt", p.description, p.description_pt),
                ],
            )
        )
    return [
        Issue(
            tab="Publico",
            row=None,
            rule="W1",
            severity="warning",
            message=f"missing PT translation: {tipo} {rid} {field}",
        )
        for tipo, rid, fields in rows
        for field, en, pt in fields
        if pt is None and en
    ]
