"""Render tests over the fixture-based PublishedData."""

from __future__ import annotations

import datetime
import re
import shutil
from pathlib import Path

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
        assert "Interno X" not in path.read_text(encoding="utf-8")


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
        assert 'class="lang-toggle mono"' in html and "hidden>\n<button" in html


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
    assert len(js.encode("utf-8")) < 2048
    for forbidden in ("eval(", "innerHTML", "document.write", "http"):
        assert forbidden not in js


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
    assert "<title>Lucas Lavnicki – Senior Data Engineer</title>" in html
    assert 'data-title-pt="Lucas Lavnicki – Senior Data Engineer"' in html
    assert '<meta property="og:type" content="website">' in html
    assert f'<meta property="og:url" content="{real.base_url}">' in html
    assert '<meta property="og:title" content="Lucas Lavnicki – Senior Data Engineer">' in html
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
    assert "Production experience · deepening" in card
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
    assert "Experiência em produção · aprofundando" in pt and "Estudo contínuo" in pt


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
