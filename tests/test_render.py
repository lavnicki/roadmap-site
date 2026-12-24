"""Render tests over the fixture-based PublishedData."""

from __future__ import annotations

import datetime
import re
import shutil
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

import pytest

from roadmap.config import load_config
from roadmap.extract import load_fixture
from roadmap.models import PublishedData
from roadmap.parse import parse_sheets
from roadmap.render import missing_pt_content, render_site
from roadmap.transform import build_published

ROOT = Path(__file__).resolve().parents[1]
CONTENT = ROOT / "tests/fixtures/content"
CONFIG = load_config(ROOT / "tests/fixtures/site.yaml")


@pytest.fixture(scope="module")
def data() -> PublishedData:
    parsed, issues = parse_sheets(load_fixture(ROOT / "tests/fixtures/valid.json"), 2026)
    assert issues == []
    return build_published(
        parsed,
        config=CONFIG,
        case_ids={"private-proj"},
        today=datetime.date(2027, 2, 1),
        previous=None,
        min_weeks=4,
    )


@pytest.fixture(scope="module")
def site(data: PublishedData, tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, list[Path]]:
    out = tmp_path_factory.mktemp("dist") / "dist"
    return out, render_site(data, CONFIG, CONTENT, out)


def test_files_written(site: tuple[Path, list[Path]]) -> None:
    out, paths = site
    assert paths == sorted(paths)
    assert (out / "cases/private-proj.html").exists()
    assert (out / "style.css").exists()
    assert (out / ".nojekyll").exists()


def test_index_content(site: tuple[Path, list[Path]]) -> None:
    html = (site[0] / "index.html").read_text(encoding="utf-8")
    assert html.count("<script") == 1
    assert '<script src="lang.js" defer></script>' in html
    assert html.count("<h1") == 2  # one per language block (ADR-18)
    assert "Data Platforms" in html
    for hidden in ("Secret Competency", "Hidden Project", "Gamma Course"):
        assert hidden not in html
    assert html.count("View credential") == 1
    assert "6.5/9.5 h" in html
    assert "Dec 2026" in html
    assert 'id="chart-title"' in html
    assert "data last updated 2027-02-01" in html  # footer (ADR-27)


def test_provision_is_the_first_pipeline_step(site: tuple[Path, list[Path]]) -> None:
    # specs/infra-terraform R6: the DAG shows that the infrastructure is code.
    html = (site[0] / "index.html").read_text(encoding="utf-8")
    steps = html.split('aria-label="Pipeline that builds this site"', 1)[1].split("</ol>", 1)[0]
    assert steps.index(">provision<") < steps.index(">extract<")
    # The steps are one short line now; the guarantees carry the detail (data-platform R7).
    assert "<small" not in steps


def test_no_forbidden_text_anywhere(site: tuple[Path, list[Path]]) -> None:
    for path in site[1]:
        assert b"Interno X" not in path.read_bytes()  # bytes: includes the preview PNG


def test_case_page_links(site: tuple[Path, list[Path]]) -> None:
    html = (site[0] / "cases/private-proj.html").read_text(encoding="utf-8")
    assert "../index.html" in html
    assert 'href="../style.css"' in html
    assert "<h2>Architecture</h2>" in html


def test_no_chart_when_weekly_empty(data: PublishedData, tmp_path: Path) -> None:
    empty = data.model_copy(update={"weekly": []})
    render_site(empty, CONFIG, CONTENT, tmp_path / "d")
    assert 'id="chart-title"' not in (tmp_path / "d/index.html").read_text(encoding="utf-8")


def test_deterministic(data: PublishedData, tmp_path: Path) -> None:
    render_site(data, CONFIG, CONTENT, tmp_path / "a")
    render_site(data, CONFIG, CONTENT, tmp_path / "b")
    for name in ("index.html", "cases/private-proj.html", "style.css"):
        assert (tmp_path / "a" / name).read_bytes() == (tmp_path / "b" / name).read_bytes()


def test_languages_line_in_hero(data: PublishedData, tmp_path: Path) -> None:
    line = "English: B2 · ongoing coaching (speaking & writing)"
    render_site(data, CONFIG.model_copy(update={"languages": [line]}), CONTENT, tmp_path / "a")
    html = (tmp_path / "a/index.html").read_text(encoding="utf-8")
    assert 'class="languages"' in html and "English: B2" in html
    render_site(data, CONFIG, CONTENT, tmp_path / "b")
    assert 'class="languages"' not in (tmp_path / "b/index.html").read_text(encoding="utf-8")


def test_diagrams_copied_only_when_shown(data: PublishedData, tmp_path: Path) -> None:
    diagrams = tmp_path / "diagrams"
    diagrams.mkdir()
    svg = "<svg viewBox='0 0 4 4'><title>diagram</title><rect width='4' height='4'/></svg>"
    for name in ("roadmap-site", "private-proj", "unused"):
        (diagrams / f"{name}.svg").write_text(svg, encoding="utf-8")
    out = tmp_path / "d"
    render_site(data, CONFIG, CONTENT, out, diagrams_dir=diagrams)
    assert sorted(p.name for p in (out / "diagrams").iterdir()) == [
        "private-proj.svg",
        "roadmap-site.svg",
    ]
    assert 'src="diagrams/roadmap-site.svg"' in (out / "index.html").read_text(encoding="utf-8")
    case = (out / "cases/private-proj.html").read_text(encoding="utf-8")
    assert 'src="../diagrams/private-proj.svg"' in case and 'alt="' in case
    # The diagram closes each page, after the explanatory text (ADR-12, T26).
    assert case.index('class="panel prose"') < case.index('class="panel diagram"')
    index = (out / "index.html").read_text(encoding="utf-8")
    assert index.index('class="panel prose"') < index.index('class="panel diagram"')


def test_light_diagram_variants_use_picture(data: PublishedData, tmp_path: Path) -> None:
    """A ``-light.svg`` file is a variant, copied with its diagram and shown via <picture>."""
    diagrams = tmp_path / "diagrams"
    diagrams.mkdir()
    svg = "<svg viewBox='0 0 4 4'><title>diagram</title><rect width='4' height='4'/></svg>"
    for name in ("roadmap-site", "roadmap-site-light", "private-proj", "unused-light"):
        (diagrams / f"{name}.svg").write_text(svg, encoding="utf-8")
    out = tmp_path / "d"
    render_site(data, CONFIG, CONTENT, out, diagrams_dir=diagrams)
    assert sorted(p.name for p in (out / "diagrams").iterdir()) == [
        "private-proj.svg",
        "roadmap-site-light.svg",
        "roadmap-site.svg",
    ]
    index = (out / "index.html").read_text(encoding="utf-8")
    assert (
        '<source srcset="diagrams/roadmap-site-light.svg" '
        'media="(prefers-color-scheme: light)" data-theme-source>'
    ) in index
    assert '<a href="diagrams/roadmap-site.svg" data-theme-href><picture>' in index
    assert 'src="diagrams/roadmap-site.svg"' in index and 'width="1157"' in index
    # A diagram without a light file stays a plain image in both themes.
    case = (out / "cases/private-proj.html").read_text(encoding="utf-8")
    assert "<picture>" not in case and "data-theme" not in case.split('class="panel diagram"')[1]
    assert 'src="../diagrams/private-proj.svg"' in case


def test_no_diagram_section_without_svgs(data: PublishedData, tmp_path: Path) -> None:
    out = tmp_path / "d"
    render_site(data, CONFIG, CONTENT, out, diagrams_dir=tmp_path / "missing")
    assert 'class="panel diagram"' not in (out / "index.html").read_text(encoding="utf-8")
    assert not (out / "diagrams").exists()


# --- Both languages on one URL (spec i18n-pt-en, ADR-18, T5) ---------------------------------


def _blocks(html: str) -> dict[str, str]:
    """Split a page into its EN and PT language blocks."""
    parts = re.split(r'<div class="lang-block" data-lang="(en|pt)"', html)
    return {parts[i]: parts[i + 1] for i in range(1, len(parts), 2)}


def test_two_language_blocks_en_visible_pt_hidden(site: tuple[Path, list[Path]]) -> None:
    for page in ("index.html", "cases/private-proj.html"):
        html = (site[0] / page).read_text(encoding="utf-8")
        blocks = _blocks(html)
        assert set(blocks) == {"en", "pt"}
        assert blocks["en"].startswith(' lang="en">')
        assert blocks["pt"].startswith(' lang="pt-BR" hidden>')
        assert 'class="lang-toggle" role="group"' in html and "hidden>\n<button" in html


def test_theme_button_is_hidden_and_bilingual(site: tuple[Path, list[Path]]) -> None:
    """The theme button only appears with JS; its label follows EN | PT (ADR-35)."""
    for page in ("index.html", "cases/private-proj.html"):
        html = (site[0] / page).read_text(encoding="utf-8")
        assert html.count("data-theme-toggle") == 1
        match = re.search(r"<button [^>]*data-theme-toggle[^>]*>.*?</button>", html)
        assert match is not None
        button = match.group(0)
        assert button.startswith('<button type="button" class="theme-toggle"')
        # The label names the theme the button switches to; CSS picks one (spec R2).
        assert "aria-pressed" not in button and button.split(">")[0].endswith(" hidden")
        to_light, to_dark = button.split('<span class="theme-to-light">')[1].split(
            '<span class="theme-to-dark">'
        )
        assert '<span data-lang="en" lang="en">Light theme</span>' in to_light
        assert '<span data-lang="pt" lang="pt-BR" hidden>Tema claro</span>' in to_light
        assert '<span data-lang="en" lang="en">Dark theme</span>' in to_dark
        assert '<span data-lang="pt" lang="pt-BR" hidden>Tema escuro</span>' in to_dark
        controls = html.split('<div class="site-controls mono">')[1].split('class="backdrop"')[0]
        assert 'class="lang-toggle"' in controls and "data-theme-toggle" in controls


def test_color_scheme_metas_cover_both_themes(site: tuple[Path, list[Path]]) -> None:
    html = (site[0] / "index.html").read_text(encoding="utf-8")
    assert '<meta name="color-scheme" content="dark light">' in html
    assert 'name="theme-color" content="#070b14" media="(prefers-color-scheme: dark)"' in html
    assert 'name="theme-color" content="#f8fafc" media="(prefers-color-scheme: light)"' in html


def test_element_ids_are_unique(site: tuple[Path, list[Path]]) -> None:
    for page in ("index.html", "cases/private-proj.html"):
        ids = re.findall(r'\sid="([^"]+)"', (site[0] / page).read_text(encoding="utf-8"))
        assert ids and len(ids) == len(set(ids)), page


def test_pt_block_uses_pt_strings_and_formats(site: tuple[Path, list[Path]]) -> None:
    pt = _blocks((site[0] / "index.html").read_text(encoding="utf-8"))["pt"]
    assert "Competências" in pt and "Como este site funciona" in pt
    assert "6,5/9,5 h" in pt and "dez. 2026" in pt
    assert 'id="chart-title-pt"' in pt
    assert 'id="competencies-pt"' in pt
    # Sheet text without a PT translation falls back to English (ADR-21).
    assert "Data Platforms" in pt


def test_en_block_keeps_todays_ids(site: tuple[Path, list[Path]]) -> None:
    en = _blocks((site[0] / "index.html").read_text(encoding="utf-8"))["en"]
    for name in ("competencies", "courses", "projects", "how-this-site-works", "chart-title"):
        assert f'id="{name}"' in en


def test_pt_title_on_html_element(site: tuple[Path, list[Path]]) -> None:
    html = (site[0] / "index.html").read_text(encoding="utf-8")
    assert re.search(r'<html lang="en" data-title-en="[^"]+" data-title-pt="[^"]+">', html)


def test_pt_content_file_used_when_present(data: PublishedData, tmp_path: Path) -> None:
    content = tmp_path / "content"
    shutil.copytree(CONTENT, content)
    (content / "about.pt.md").write_text("Texto sobre o site em português.\n", encoding="utf-8")
    out = tmp_path / "out"
    render_site(data, CONFIG, content, out)
    blocks = _blocks((out / "index.html").read_text(encoding="utf-8"))
    assert "Texto sobre o site em português." in blocks["pt"]
    assert "Texto sobre o site em português." not in blocks["en"]
    assert missing_pt_content(data, content) == ["cases/private-proj.md"]


def test_missing_pt_content_lists_everything_without_translation(data: PublishedData) -> None:
    assert missing_pt_content(data, CONTENT) == ["about.md", "cases/private-proj.md"]


def test_pt_case_page_links_keep_the_language(site: tuple[Path, list[Path]]) -> None:
    case = _blocks((site[0] / "cases/private-proj.html").read_text(encoding="utf-8"))
    assert 'href="../index.html"' in case["en"]
    assert 'href="../index.html?lang=pt"' in case["pt"]
    index = _blocks((site[0] / "index.html").read_text(encoding="utf-8"))
    assert 'cases/private-proj.html"' in index["en"]
    assert 'cases/private-proj.html?lang=pt"' in index["pt"]


def test_lang_js_is_written_small_and_safe(site: tuple[Path, list[Path]]) -> None:
    out, paths = site
    js_path = out / "lang.js"
    assert js_path in paths
    js = js_path.read_text(encoding="utf-8")
    assert (
        len(js.encode("utf-8")) < 4096
    )  # language + theme toggles, visit counter (ADR-35, ADR-40)
    for forbidden in ("eval(", "innerHTML", "document.write", "http"):
        assert forbidden not in js
    # Theme choice only through the saved value and <html data-theme> (ADR-34, ADR-35).
    assert 'localStorage.getItem("theme")' in js and "data-theme" in js
    assert 'theme !== "light" && theme !== "dark"' in js


def test_case_page_loads_lang_js_from_root(site: tuple[Path, list[Path]]) -> None:
    html = (site[0] / "cases/private-proj.html").read_text(encoding="utf-8")
    assert html.count("<script") == 1
    assert '<script src="../lang.js" defer></script>' in html


def _head_and_hero(html: str) -> str:
    head = html.split("</head>", 1)[0]
    heroes = re.findall(r'<header class="hero">.*?</header>', html, flags=re.S)
    return head + "".join(heroes)


def test_header_title_and_metas_state_the_current_role(data: PublishedData, tmp_path: Path) -> None:
    # Spec derived-numbers R1 and R5 acceptance, over the real config.
    real = load_config(ROOT / "config/site.yaml")
    out = tmp_path / "dist"
    render_site(data, real, CONTENT, out)
    html = (out / "index.html").read_text(encoding="utf-8")
    top = _head_and_hero(html)
    assert "AI Data Engineer" not in top and "→" not in top
    for course in data.courses:
        assert course.name not in top
    assert "<title>Lucas Lavnicki — Senior Data Engineer</title>" in html
    assert 'data-title-pt="Lucas Lavnicki — Senior Data Engineer"' in html
    assert '<meta property="og:type" content="website">' in html
    assert f'<meta property="og:url" content="{real.base_url}">' in html
    assert '<meta property="og:title" content="Lucas Lavnicki — Senior Data Engineer">' in html
    assert 'class="subtitle' not in html and 'class="platform' not in html
    case = (out / "cases/private-proj.html").read_text(encoding="utf-8")
    assert f'<meta property="og:url" content="{real.base_url}cases/private-proj.html">' in case


def test_hero_intro_and_meta_come_from_the_sheet(site: tuple[Path, list[Path]]) -> None:
    html = (site[0] / "index.html").read_text(encoding="utf-8")
    meta = "Example meta description of the portfolio."
    assert f'<meta name="description" content="{meta}">' in html
    assert f'<meta property="og:description" content="{meta}">' in html
    blocks = _blocks(html)
    assert '<p class="summary">Example work introduction.</p>' in blocks["en"]
    assert '<p class="summary">Example direction introduction.</p>' in blocks["en"]
    # PT text where the sheet has it, EN fallback otherwise.
    assert '<p class="summary">Introdução de trabalho de exemplo.</p>' in blocks["pt"]
    assert '<p class="summary">Example direction introduction.</p>' in blocks["pt"]


def test_hero_hides_empty_intro_and_meta_falls_back(data: PublishedData, tmp_path: Path) -> None:
    empty = data.profile.model_copy(
        update={"intro_direction": "", "meta": "", "meta_pt": None, "intro_work_pt": None}
    )
    out = tmp_path / "dist"
    render_site(data.model_copy(update={"profile": empty}), CONFIG, CONTENT, out)
    html = (out / "index.html").read_text(encoding="utf-8")
    assert html.count('<p class="summary">Example work introduction.</p>') == 2
    assert "Example direction introduction." not in html
    assert '<meta name="description" content="Example work introduction.">' in html


def _card(html: str, comp_id: str) -> str:
    m = re.search(
        rf'<article class="card layer" id="competency-{comp_id}">(.*?)</article>', html, re.S
    )
    assert m is not None
    return m.group(1)


def test_experience_card_has_no_percentage_or_bar(site: tuple[Path, list[Path]]) -> None:
    # ADR-22 acceptance: nothing like a progress figure at competency level for experience.
    html = (site[0] / "index.html").read_text(encoding="utf-8")
    card = _card(html, "data-platforms")
    head = card.split("<h4", 1)[0]
    assert "%" not in head and "<progress" not in card and 'class="meter"' not in card
    assert "Production experience" in card
    assert '<h4 class="mono">deepening</h4>' in card
    assert re.search(r"\d+\.\d/\d+\.\d h", card)  # each course keeps its own hours


def test_learning_card_shows_ongoing_study(data: PublishedData, tmp_path: Path) -> None:
    comps = [
        c.model_copy(update={"kind": "learning", "pct": 82.1}) if c.id == "data-platforms" else c
        for c in data.competencies
    ]
    out = tmp_path / "dist"
    render_site(data.model_copy(update={"competencies": comps}), CONFIG, CONTENT, out)
    html = (out / "index.html").read_text(encoding="utf-8")
    card = _card(html, "data-platforms")
    assert "Ongoing study" in card and "<progress" in card and "82.1%" in card


def test_pt_kind_labels(site: tuple[Path, list[Path]]) -> None:
    pt = _blocks((site[0] / "index.html").read_text(encoding="utf-8"))["pt"]
    assert "Experiência em produção" in pt and "Estudo contínuo" in pt


def test_how_it_works_is_proportional(data: PublishedData, tmp_path: Path) -> None:
    # Spec evidence-layers R7 (ADR-32), over the real about texts.
    values = {
        lang: {"leak_cases": "81", "leak_precision": "100%", "leak_recall": "100%"}
        for lang in ("en", "pt")
    }
    content = tmp_path / "content"
    shutil.copytree(CONTENT, content)
    for name in ("about.md", "about.pt.md"):
        shutil.copy(ROOT / "content" / name, content / name)
    out = tmp_path / "dist"
    render_site(data, CONFIG, content, out, values=values, today=datetime.date(2027, 2, 2))
    blocks = _blocks((out / "index.html").read_text(encoding="utf-8"))
    for lang, agents in (("en", "AI coding agents"), ("pt", "agentes de IA")):
        how = blocks[lang].split('id="how-this-site-works', 1)[1].split("</section>", 1)[0]
        prose = how.split('class="panel prose"', 1)[1].split("</div>", 1)[0]
        assert "<h3>" not in prose
        assert prose.count("<li>") <= 4
        assert agents in prose
        assert not re.search(r"change management|observability|observabilidade", how, re.I)
        if 'class="panel diagram"' in how:
            assert how.index('class="panel prose"') < how.index('class="panel diagram"')
    footer = (out / "index.html").read_text(encoding="utf-8").split('<footer class="footer">')[1]
    assert "deployed 2027-02-02" in footer and "deploy em 2027-02-02" in footer
    case = (out / "cases/private-proj.html").read_text(encoding="utf-8")
    assert "deployed 2027-02-02" in case


# --- Evidence layers: hero, cards, How it runs (spec evidence-layers R1-R8, T7, T8) -----------


def _by_id(html: str, tag: str, element_id: str) -> str:
    m = re.search(rf'<{tag}\b[^>]*\bid="{element_id}"[^>]*>(.*?)</{tag}>', html, re.S)
    assert m is not None, element_id
    return m.group(1)


def test_hero_prompt_skills_and_no_kpis(site: tuple[Path, list[Path]]) -> None:
    html = (site[0] / "index.html").read_text(encoding="utf-8")
    blocks = _blocks(html)
    assert "lucas@roadmap" in html and "lucas@data-platform" not in html
    assert 'class="kpis"' not in html and "days in operation" not in html
    for lang, label in (("en", "At work"), ("pt", "No trabalho")):
        hero = re.search(r'<header class="hero">.*?</header>', blocks[lang], re.S)
        assert hero is not None
        text = hero.group(0)
        assert f'<h2 class="mono at-work-label">{label}</h2>' in text
        assert text.index("Example Skill A") < text.index("Example Skill B")
        assert '<ul class="skills mono">' in text


def test_hero_without_skills_renders_no_at_work(data: PublishedData, tmp_path: Path) -> None:
    prof = data.profile.model_copy(update={"skills": []})
    render_site(data.model_copy(update={"profile": prof}), CONFIG, CONTENT, tmp_path / "d")
    html = (tmp_path / "d/index.html").read_text(encoding="utf-8")
    assert "at-work-label" not in html and 'class="skills' not in html


def test_title_and_metas_have_no_platform_or_infrastructure(
    site: tuple[Path, list[Path]],
) -> None:
    for page in ("index.html", "cases/private-proj.html"):
        html = (site[0] / page).read_text(encoding="utf-8")
        head = html.split("</head>", 1)[0]
        for pattern in (
            r"<title>(.*?)</title>",
            r'<meta name="description" content="(.*?)">',
            r'<meta property="og:title" content="(.*?)">',
            r'<meta property="og:description" content="(.*?)">',
        ):
            m = re.search(pattern, head)
            assert m is not None, pattern
            assert not re.search(r"platform|infrastructure", m.group(1), re.I)
    html = (site[0] / "index.html").read_text(encoding="utf-8")
    assert "<title>Lucas Lavnicki — Senior Data Engineer</title>" in html
    assert '<meta property="og:title" content="Lucas Lavnicki — Senior Data Engineer">' in html


def _card_by_id(html: str, comp_id: str) -> str:
    return _by_id(html, "article", f"competency-{comp_id}")


def test_per_kind_labels_and_no_meter_for_experience_and_practice(
    site: tuple[Path, list[Path]],
) -> None:
    blocks = _blocks((site[0] / "index.html").read_text(encoding="utf-8"))
    expected = {
        "en": {
            "data-platforms": "Production experience",
            "practice-comp": "Practicing in personal projects",
        },
        "pt": {
            "data-platforms-pt": "Experiência em produção",
            "practice-comp-pt": "Praticando em projetos pessoais",
        },
    }
    for lang, comps in expected.items():
        for card_id, label in comps.items():
            card = _card_by_id(blocks[lang], card_id)
            assert label in card
            assert "<progress" not in card and "meter" not in card and "%" not in card
    assert "Ongoing study" in _card_by_id(blocks["en"], "llm-engineering")


def test_experience_card_lists_evidence_bullets(site: tuple[Path, list[Path]]) -> None:
    blocks = _blocks((site[0] / "index.html").read_text(encoding="utf-8"))
    en = _card_by_id(blocks["en"], "data-platforms")
    assert '<h4 class="mono">Evidence</h4>' in en
    assert en.count("<li>Example evidence") == 3
    assert en.index("evidence one") < en.index("evidence two") < en.index("evidence three")
    assert '<h4 class="mono">deepening</h4>' in en
    pt = _card_by_id(blocks["pt"], "data-platforms-pt")
    assert '<h4 class="mono">Evidências</h4>' in pt
    assert "<li>Evidência de exemplo um.</li>" in pt
    assert "<li>Example evidence two.</li>" in pt  # EN fallback
    assert '<h4 class="mono">aprofundamento</h4>' in pt


def test_practice_links_resolve_in_both_languages(site: tuple[Path, list[Path]]) -> None:
    out = site[0]
    index = (out / "index.html").read_text(encoding="utf-8")
    case = (out / "cases/private-proj.html").read_text(encoding="utf-8")
    page_ids = {
        "": set(re.findall(r'\sid="([^"]+)"', index)),
        "cases/private-proj.html": set(re.findall(r'\sid="([^"]+)"', case)),
    }
    blocks = _blocks(index)
    for lang, suffix in (("en", ""), ("pt", "-pt")):
        card = _card_by_id(blocks[lang], "practice-comp" + suffix)
        assert ("Where it runs" if lang == "en" else "Onde roda") in card
        links = re.findall(r'href="([^"]*#[^"]+)"', card)
        assert len(links) == 2
        for href in links:
            page, _, anchor = href.partition("#")
            assert anchor in page_ids[page.split("?")[0]], href
        assert f"#how-it-runs-public-proj{suffix}" in links
        assert card.count('class="link-block"') == 2  # ADR-37
        assert ("How it runs" if lang == "en" else "Como roda") in card
        assert any(link.startswith("cases/private-proj.html") for link in links)
    # Every in-page "#..." link on both pages points to an id that exists on that page.
    for html, ids in ((index, page_ids[""]), (case, page_ids["cases/private-proj.html"])):
        for href in re.findall(r'href="#([^"]+)"', html):
            assert href == "main" or href in ids, href


def test_project_counts_demo_and_how_it_runs_links(data: PublishedData, tmp_path: Path) -> None:
    projects = [
        p.model_copy(update={"tests": 42, "eval_cases": 7}) if p.id == "private-proj" else p
        for p in data.projects
    ]
    out = tmp_path / "d"
    render_site(data.model_copy(update={"projects": projects}), CONFIG, CONTENT, out)
    html = (out / "index.html").read_text(encoding="utf-8")
    pattern = r'<article class="card project".*?</article>'
    cards = re.findall(pattern, html, re.S)
    assert len(cards) == 4  # two projects x two languages
    assert sum("42 tests · 7 eval cases" in c for c in cards) == 1
    assert sum("42 testes · 7 casos de eval" in c for c in cards) == 1
    outside = re.sub(pattern, "", html, flags=re.S)
    assert "42 test" not in outside and "eval cases" not in outside
    for card in cards:
        assert "Built with" in card or "Feito com" in card
        if "Private Project" in card:
            assert 'href="https://demo.example.com/agent" target="_blank" rel="noopener"' in card
            assert "Try the demo" in card or "Testar a demo" in card
            assert "Live demo" not in card and "Demo ao vivo" not in card
            assert "cases/private-proj.html" in card and "#how-it-runs" in card
            # ADR-37: "How it runs" is a button like the other card actions.
            case_button = r'<a class="button" href="cases/private-proj.html[^"]*#how-it-runs'
            assert re.search(case_button, card)
        else:
            assert "demo.example.com" not in card and "counts" not in card
            assert "#how-it-runs-public-proj" in card
            assert re.search(r'<a class="button" href="#how-it-runs-public-proj', card)  # ADR-37


def test_project_counts_partial(data: PublishedData, tmp_path: Path) -> None:
    projects = [p.model_copy(update={"tests": 5}) for p in data.projects]
    render_site(data.model_copy(update={"projects": projects}), CONFIG, CONTENT, tmp_path / "d")
    html = (tmp_path / "d/index.html").read_text(encoding="utf-8")
    assert "5 tests</p>" in html and "eval cases" not in html


def test_case_page_how_it_runs_section(site: tuple[Path, list[Path]]) -> None:
    case = (site[0] / "cases/private-proj.html").read_text(encoding="utf-8")
    blocks = _blocks(case)
    en = _by_id(blocks["en"], "section", "how-it-runs")
    assert "<h2>How it runs</h2>" in en
    assert en.index("Where it runs") < en.index("On failure")
    assert "Provisioning" not in en  # empty groups are omitted
    assert "blob/main" not in en and ">evidence<" not in en  # private project: no evidence link
    pt = _by_id(blocks["pt"], "section", "how-it-runs-pt")
    assert "<h2>Como roda</h2>" in pt and "Em caso de falha" in pt
    assert 'href="https://demo.example.com/agent"' in blocks["en"]
    assert blocks["en"].index('id="how-it-runs"') > blocks["en"].index('class="panel prose"')


def test_home_how_it_runs_details_with_public_evidence(site: tuple[Path, list[Path]]) -> None:
    blocks = _blocks((site[0] / "index.html").read_text(encoding="utf-8"))
    for lang, suffix, title, evidence in (
        ("en", "", "How it runs", "evidence"),
        ("pt", "-pt", "Como roda", "evidência"),
    ):
        details = _by_id(blocks[lang], "details", f"how-it-runs-public-proj{suffix}")
        assert f'<summary class="mono">{title}</summary>' in details
        links = re.findall(rf'href="([^"]+)" target="_blank" rel="noopener">{evidence}<', details)
        assert len(links) == 4 and all("/blob/main/" in link for link in links)
    en = blocks["en"].split('id="how-this-site-works', 1)[1]
    assert en.index('class="panel prose"') < en.index("<details") < en.index('class="run mono"')


def test_home_details_comes_before_the_diagram(data: PublishedData, tmp_path: Path) -> None:
    diagrams = tmp_path / "diagrams"
    diagrams.mkdir()
    for name in ("roadmap-site", "private-proj"):
        (diagrams / f"{name}.svg").write_text("<svg viewBox='0 0 4 4'/>", encoding="utf-8")
    render_site(data, CONFIG, CONTENT, tmp_path / "d", diagrams_dir=diagrams)
    index = (tmp_path / "d/index.html").read_text(encoding="utf-8")
    assert index.index('<details class="panel"') < index.index('class="panel diagram"')
    case = (tmp_path / "d/cases/private-proj.html").read_text(encoding="utf-8")
    assert case.index('id="how-it-runs"') < case.index('class="panel diagram"')


def test_strings_en_pt_key_parity() -> None:
    from roadmap.i18n import load_strings
    from roadmap.render import STRINGS_PATH

    strings = load_strings(STRINGS_PATH)
    assert set(strings["en"]) == set(strings["pt"])
    assert not [k for k in strings["en"] if k.startswith("hero.kpi") or k == "hero.platform_label"]


class _AnchorParser(HTMLParser):
    """Collect every <a> with its attributes and whether it holds an sr-only span."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.anchors: list[dict[str, Any]] = []
        self._current: dict[str, Any] | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = {name: value or "" for name, value in attrs}
        if tag == "a":
            self._current = {"attrs": dict(attrs), "sr_only": False}
            self.anchors.append(self._current)
        elif tag == "span" and self._current is not None:
            if "sr-only" in values.get("class", "").split():
                self._current["sr_only"] = True

    def handle_endtag(self, tag: str) -> None:
        if tag == "a":
            self._current = None


def test_external_links_open_in_new_tab(site: tuple[Path, list[Path]]) -> None:
    out, _ = site
    external = 0
    for path in sorted(out.rglob("*.html")):
        parser = _AnchorParser()
        parser.feed(path.read_text(encoding="utf-8"))
        parser.close()
        for anchor in parser.anchors:
            attrs = anchor["attrs"]
            href = attrs.get("href") or ""
            where = f"{path.relative_to(out).as_posix()} href={href!r}"
            if href.startswith(("http://", "https://")):
                external += 1
                assert attrs.get("target") == "_blank", where
                assert "noopener" in (attrs.get("rel") or "").split(), where
                assert anchor["sr_only"], where
            else:
                assert "target" not in attrs, where
    assert external > 0
    blocks = _blocks((out / "index.html").read_text(encoding="utf-8"))
    assert "abre em nova guia" in blocks["pt"]
    assert "opens in a new tab" in blocks["en"]


CSP_ADR19 = (
    "default-src 'self'; img-src 'self' data:; style-src 'self'; script-src 'self'; "
    "base-uri 'none'; form-action 'none'; object-src 'none'"
)


def test_visit_counter_off_without_code(site: tuple[Path, list[Path]]) -> None:
    # Spec visit-counter R3: the fixture config has no goatcounter_code.
    out, _ = site
    for page in ("index.html", "cases/private-proj.html"):
        html = (out / page).read_text(encoding="utf-8")
        assert "data-count" not in html and "goatcounter" not in html
        assert f'content="{CSP_ADR19}"' in html


def test_visit_counter_on_with_code(data: PublishedData, tmp_path: Path) -> None:
    # Spec visit-counter R1, R2 over the real config.
    real = load_config(ROOT / "config/site.yaml")
    assert real.goatcounter_code == "lavnicki"
    out = tmp_path / "dist"
    render_site(data, real, CONTENT, out)
    csp = CSP_ADR19.replace("data:;", "data: https://lavnicki.goatcounter.com;")
    for page in ("index.html", "cases/private-proj.html"):
        html = (out / page).read_text(encoding="utf-8")
        assert 'data-count="https://lavnicki.goatcounter.com/count"' in html
        assert f'content="{csp}"' in html
        assert len(re.findall(r"<script\b", html)) == 1  # still only lang.js


def test_lang_js_sends_the_count_only_from_the_page(site: tuple[Path, list[Path]]) -> None:
    # Spec visit-counter R1, R4: URL from data-count, opt-out, no count from automated browsers.
    out, _ = site
    js = (out / "lang.js").read_text(encoding="utf-8")
    assert "root.dataset.count" in js and "new Image()" in js
    assert '"#toggle-count"' in js and '"skipcount"' in js and "navigator.webdriver" in js
    assert "location.search" not in js.split("Visit counter", 1)[1]  # only the path is sent


# --- Old URLs (spec job-triage-agent, R6, ADR-41) ---------------------------------------------


@pytest.fixture(scope="module")
def moved(data: PublishedData, tmp_path_factory: pytest.TempPathFactory) -> Path:
    config = CONFIG.model_copy(
        update={
            "base_url": "https://lavnicki.github.io/roadmap-site/",  # an allowed link host
            "redirects": {
                "cases/old-proj.html": "cases/private-proj.html",
                "cases/private-proj.html": "index.html",  # a real page is never overwritten
            },
        }
    )
    out = tmp_path_factory.mktemp("moved") / "dist"
    render_site(data, config, CONTENT, out)
    return out


def test_redirect_page_points_to_the_new_page(moved: Path) -> None:
    html = (moved / "cases/old-proj.html").read_text(encoding="utf-8")
    assert '<html lang="en" data-redirect="private-proj.html">' in html
    refresh = '<meta http-equiv="refresh" content="0; url=private-proj.html">'
    assert f"<noscript>{refresh}</noscript>" in html
    assert '<a href="private-proj.html">' in html
    assert '<meta name="robots" content="noindex">' in html
    canonical = "https://lavnicki.github.io/roadmap-site/cases/private-proj.html"
    assert f'<link rel="canonical" href="{canonical}">' in html
    assert html.count("<script") == 1
    assert '<script src="../lang.js" defer></script>' in html
    assert "data-count" not in html  # a redirect is not a visit


def test_redirect_never_overwrites_a_generated_page(moved: Path) -> None:
    html = (moved / "cases/private-proj.html").read_text(encoding="utf-8")
    assert "data-redirect" not in html
    assert '<article class="case">' in html


def test_redirect_page_passes_the_leak_scan(moved: Path) -> None:
    from roadmap.leakscan import load_guardrails, scan_site_dir

    guardrails = load_guardrails(ROOT / "config/guardrails.yaml")
    issues = scan_site_dir(moved, ["acme-corp", "QZX"], guardrails)
    assert [i.message for i in issues if "old-proj.html" in i.message] == []


def test_lang_js_redirect_keeps_query_and_hash() -> None:
    js = (ROOT / "static/lang.js").read_text(encoding="utf-8")
    head = js.split("const ok", 1)[0]  # before anything else runs
    assert "location.replace(root.dataset.redirect + location.search + location.hash)" in head


def test_real_redirects_target_generated_case_pages() -> None:
    real = load_config(ROOT / "config/site.yaml")
    assert real.redirects == {"cases/job-search-agent.html": "cases/job-triage-agent.html"}
    for new in real.redirects.values():
        stem = Path(new).stem
        assert (ROOT / "content/cases" / f"{stem}.md").is_file()
        assert (ROOT / "content/cases" / f"{stem}.pt.md").is_file()


def test_public_project_with_case_links_to_case_and_repository(
    data: PublishedData, tmp_path: Path
) -> None:
    # ADR-43: a public repository may also have a case page; both buttons show, on both pages.
    url = "https://github.com/example/private-proj"
    projects = [
        p.model_copy(update={"repo_url": url}) if p.id == "private-proj" else p
        for p in data.projects
    ]
    out = tmp_path / "d"
    render_site(data.model_copy(update={"projects": projects}), CONFIG, CONTENT, out)
    index = (out / "index.html").read_text(encoding="utf-8")
    assert f'href="{url}"' in index and 'href="cases/private-proj.html"' in index
    assert f'href="{url}"' in (out / "cases/private-proj.html").read_text(encoding="utf-8")
