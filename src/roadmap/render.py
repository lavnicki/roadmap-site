"""Render the static site (HTML + CSS) from the published snapshot."""

from __future__ import annotations

import datetime
import posixpath
import shutil
from collections.abc import Mapping
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, StrictUndefined
from markdown_it import MarkdownIt

from roadmap.chart import render_weekly_svg
from roadmap.config import SiteConfig
from roadmap.i18n import (
    HTML_LANG,
    LANGS,
    fmt_hours,
    fmt_month_year,
    fmt_pct,
    id_for,
    load_strings,
    localized,
    status_key,
)
from roadmap.models import Project, PublishedData
from roadmap.placeholders import fill


def _repo_root() -> Path:
    """Templates live in the repo, not in the package: prefer the source checkout, else the CWD.

    With a non-editable install the module sits in site-packages, so ``parents[2]`` has no
    ``templates/``; the pipeline always runs from the repo root, so the CWD is the fallback.
    """
    source_root = Path(__file__).resolve().parents[2]
    return source_root if (source_root / "templates").is_dir() else Path.cwd()


REPO_ROOT = _repo_root()
TEMPLATES_DIR = REPO_ROOT / "templates"
STATIC_DIR = REPO_ROOT / "static"
OG_IMAGE = "og-image.png"
DIAGRAMS_DIR = STATIC_DIR / "diagrams"
LIGHT_SUFFIX = "-light"  # light-theme variant of a diagram (ADR-36)
HOME_DIAGRAM = "roadmap-site"  # architecture of this site, shown in "How this site works" (ADR-12)
STRINGS_PATH = REPO_ROOT / "config" / "strings.yaml"
PT_SUFFIX = ".pt.md"  # Portuguese version of a content file (ADR-21)


def _hours(value: float, lang: str = "en") -> str:
    return fmt_hours(value, lang)


def _pct(value: float, lang: str = "en") -> str:
    return fmt_pct(value, lang)


def _month_year(value: datetime.date, lang: str = "en") -> str:
    return fmt_month_year(value, lang)


def _slug(value: str) -> str:
    return value.lower().replace(" ", "-")


Values = Mapping[str, Mapping[str, str]]  # lang -> placeholder key -> formatted value (ADR-25)


def _make_env(values: Values) -> Environment:
    env = Environment(
        loader=FileSystemLoader(str(TEMPLATES_DIR)),
        autoescape=True,
        undefined=StrictUndefined,
        keep_trailing_newline=True,
    )
    env.filters["hours"] = _hours
    env.filters["pct"] = _pct
    env.filters["month_year"] = _month_year
    env.filters["slug"] = _slug
    # Every sheet text goes through L(), so placeholders are filled in one place.
    env.globals["L"] = lambda obj, field, lang: fill(
        localized(obj, field, lang) or "", values.get(lang, {})
    )
    env.globals["sid"] = id_for
    env.globals["status_key"] = status_key
    return env


def _read_localized(path: Path, lang: str) -> str:
    """Read ``x.md`` for EN or ``x.pt.md`` for PT, falling back to EN when it is missing."""
    if lang != "en":
        translated = path.with_name(path.stem + PT_SUFFIX)
        if translated.is_file():
            return translated.read_text(encoding="utf-8")
    return path.read_text(encoding="utf-8")


def missing_pt_content(data: PublishedData, content_dir: Path) -> list[str]:
    """Content files shown on the site that have no Portuguese version (warnings, ADR-21)."""
    content_dir = Path(content_dir)
    paths = [content_dir / "about.md"] + [
        content_dir / "cases" / f"{p.id}.md" for p in data.projects if p.case_path is not None
    ]
    return [
        path.relative_to(content_dir).as_posix()
        for path in paths
        if not path.with_name(path.stem + PT_SUFFIX).is_file()
    ]


def _profile(data: PublishedData, config: SiteConfig, lang: str) -> dict[str, object]:
    """Headline, intro texts and languages for one language; EN text when PT is missing."""
    prof = data.profile
    if lang == "pt":
        return {
            "headline": config.pt.headline if config.pt is not None else prof.headline,
            "intro_work": prof.intro_work_pt or prof.intro_work,
            "intro_direction": prof.intro_direction_pt or prof.intro_direction,
            "languages": config.pt.languages if config.pt is not None else config.languages,
        }
    return {
        "headline": prof.headline,
        "intro_work": prof.intro_work,
        "intro_direction": prof.intro_direction,
        "languages": config.languages,
    }


def _meta(data: PublishedData, lang: str = "en") -> str:
    """Meta description: the ``meta`` row (PT falls back to EN), else the work introduction."""
    prof = data.profile
    if lang == "pt":
        return prof.meta_pt or prof.meta or prof.intro_work_pt or prof.intro_work
    return prof.meta or prof.intro_work


def _page_title(config: SiteConfig, prof: Mapping[str, object]) -> str:
    """``Name — Headline`` for <title> and og:title (spec R1)."""
    return f"{config.name} — {prof['headline']}"


def _site_project(data: PublishedData, config: SiteConfig) -> Project | None:
    """The published project hosted in this repository (its "How it runs" lives on the home)."""
    for project in data.projects:
        if project.repo_url and project.repo_url == config.repo_url:
            return project
    return None


def _blocks(strings: dict[str, dict[str, str]], **per_lang: object) -> list[dict[str, object]]:
    """One render context per language (ADR-18); ``per_lang`` values are callables of ``lang``."""
    blocks: list[dict[str, object]] = []
    for lang in LANGS:
        block: dict[str, object] = {
            "lang": lang,
            "html_lang": HTML_LANG[lang],
            "t": strings[lang],
            "query": "" if lang == "en" else f"?lang={lang}",
        }
        for key, make in per_lang.items():
            block[key] = make(lang)  # type: ignore[operator]
        blocks.append(block)
    return blocks


def _case_title(project: Project, config: SiteConfig, lang: str, values: Values) -> str:
    return f"{fill(localized(project, 'title', lang), values.get(lang, {}))} – {config.name}"


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)


def render_site(
    data: PublishedData,
    config: SiteConfig,
    content_dir: Path,
    out_dir: Path,
    diagrams_dir: Path | None = None,
    values: Values | None = None,
    today: datetime.date | None = None,
) -> list[Path]:
    """Write the whole site into ``out_dir`` (recreated) and return the sorted written paths.

    Architecture diagrams (ADR-12) are static SVGs named ``<HOME_DIAGRAM>.svg`` or
    ``<project id>.svg``; only the ones a page actually shows are copied, together with their
    ``-light.svg`` variant when there is one (ADR-36).
    ``values`` fills the ``{key}`` placeholders of sheet and content text per language; without
    it any placeholder fails the render (ADR-25).
    """
    values = values or {}
    deployed = today or data.data_updated_at  # footer: this deploy's date (ADR-27)
    diagrams_dir = DIAGRAMS_DIR if diagrams_dir is None else Path(diagrams_dir)
    stems = {p.stem for p in diagrams_dir.glob("*.svg")} if diagrams_dir.is_dir() else set()
    # ``<name>-light.svg`` is the light-theme variant of ``<name>.svg``, not a diagram (ADR-36).
    light = {s.removesuffix(LIGHT_SUFFIX) for s in stems if s.endswith(LIGHT_SUFFIX)}
    available = {s for s in stems if not s.endswith(LIGHT_SUFFIX)}
    light &= available
    used: set[str] = set()
    env = _make_env(values)
    md = MarkdownIt("commonmark", {"html": False})
    content_dir = Path(content_dir)
    out_dir = Path(out_dir)

    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True)

    strings = load_strings(STRINGS_PATH)
    about_path = content_dir / "about.md"
    written: list[Path] = []

    index = env.get_template("index.html").render(
        root="",
        data=data,
        config=config,
        strings=strings,
        title_en=_page_title(config, _profile(data, config, "en")),
        title_pt=_page_title(config, _profile(data, config, "pt")),
        og_url=config.base_url,
        meta_en=_meta(data),
        courses={c.id: c for c in data.courses},
        projects={p.id: p for p in data.projects},
        site_project=_site_project(data, config),
        home_diagram=HOME_DIAGRAM if HOME_DIAGRAM in available else None,
        home_diagram_light=HOME_DIAGRAM in light,
        deployed=deployed,
        blocks=_blocks(
            strings,
            prof=lambda lang: _profile(data, config, lang),
            v=lambda lang: values.get(lang, {}),
            chart_svg=lambda lang: render_weekly_svg(data.weekly, lang=lang),
            about_html=lambda lang: md.render(
                fill(_read_localized(about_path, lang), values.get(lang, {}))
            ),
        ),
    )
    if HOME_DIAGRAM in available:
        used.add(HOME_DIAGRAM)
    path = out_dir / "index.html"
    _write(path, index)
    written.append(path)

    case_template = env.get_template("case.html")
    for project in data.projects:
        if project.case_path is None:
            continue
        case_path = content_dir / "cases" / f"{project.id}.md"
        path = out_dir / "cases" / f"{project.id}.html"
        _write(
            path,
            case_template.render(
                root="../",
                config=config,
                strings=strings,
                project=project,
                title_pt=_case_title(project, config, "pt", values),
                og_url=f"{config.base_url}cases/{project.id}.html",
                deployed=deployed,
                data=data,
                diagram=project.id if project.id in available else None,
                diagram_light=project.id in light,
                blocks=_blocks(
                    strings,
                    case_html=lambda lang, case_path=case_path: md.render(
                        fill(_read_localized(case_path, lang), values.get(lang, {}))
                    ),
                ),
            ),
        )
        written.append(path)
        if project.id in available:
            used.add(project.id)

    # Old URLs (ADR-41): a page that sends the visitor on, unless that path is a real page.
    redirect_template = env.get_template("redirect.html")
    for old_path, new_path in sorted(config.redirects.items()):
        path = out_dir / old_path
        if path in written:
            continue
        depth = old_path.count("/")
        _write(
            path,
            redirect_template.render(
                root="../" * depth,
                config=config,
                target=posixpath.relpath(new_path, posixpath.dirname(old_path) or "."),
                canonical=f"{config.base_url}{new_path}",
            ),
        )
        written.append(path)

    for name in sorted(used):
        path = out_dir / "diagrams" / f"{name}.svg"
        _write(path, (diagrams_dir / f"{name}.svg").read_text(encoding="utf-8"))
        written.append(path)
        if name in light:
            path = out_dir / "diagrams" / f"{name}{LIGHT_SUFFIX}.svg"
            _write(path, (diagrams_dir / f"{name}{LIGHT_SUFFIX}.svg").read_text(encoding="utf-8"))
            written.append(path)

    path = out_dir / "style.css"
    _write(path, (STATIC_DIR / "style.css").read_text(encoding="utf-8"))
    written.append(path)

    path = out_dir / "lang.js"
    _write(path, (STATIC_DIR / "lang.js").read_text(encoding="utf-8"))
    written.append(path)

    # Link preview image (spec link-preview, ADR-38): the one binary file the scan accepts.
    path = out_dir / OG_IMAGE
    path.write_bytes((STATIC_DIR / OG_IMAGE).read_bytes())
    written.append(path)

    path = out_dir / ".nojekyll"
    _write(path, "")
    written.append(path)

    return sorted(written)
