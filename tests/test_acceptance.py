"""Acceptance criteria of spec evidence-layers on the built fixture site (R1, R4, R7)."""

from __future__ import annotations

import re

import pytest

from roadmap.cli import main
from tests.test_cli import BASE, FIX

FORBIDDEN_IN_HEADER = re.compile(r"platform|plataforma|infrastructure|infraestrutura", re.I)
COUNTED = re.compile(r"\d[\d.,]*\s+(?:tests|testes|eval cases|casos de eval)\b", re.I)


@pytest.fixture(scope="module")
def pages(tmp_path_factory: pytest.TempPathFactory) -> dict[str, str]:
    out = tmp_path_factory.mktemp("site")
    assert main([*BASE, "--fixture", str(FIX / "valid.json"), "--out", str(out)]) == 0
    return {
        str(p.relative_to(out)).replace("\\", "/"): p.read_text(encoding="utf-8")
        for p in out.rglob("*.html")
    }


def _head_texts(html: str) -> list[str]:
    head = html.split("</head>", 1)[0]
    texts = re.findall(r"<title>(.*?)</title>", head, re.S)
    texts += re.findall(
        r'<meta (?:name="description"|property="og:(?:title|description)") content="([^"]*)"', head
    )
    return texts


def test_r1_header_title_and_metas_have_no_platform_or_infrastructure(
    pages: dict[str, str],
) -> None:
    for name, html in pages.items():
        texts = _head_texts(html)
        assert texts, name
        for text in texts:
            assert not FORBIDDEN_IN_HEADER.search(text), (name, text)
    for headline in re.findall(r'<p class="headline">(.*?)</p>', pages["index.html"], re.S):
        assert not FORBIDDEN_IN_HEADER.search(headline)


def test_r4_no_aggregates_no_operational_counters(pages: dict[str, str]) -> None:
    for name, html in pages.items():
        text = re.sub(r"<[^>]+>", " ", html)
        assert not re.search(r"days in operation|dias em opera", text, re.I), name
        assert not re.search(r"\bdeploys\b", text, re.I), name
        assert 'class="kpis"' not in html, name


def test_r4_counts_only_inside_project_cards(pages: dict[str, str]) -> None:
    html = pages["index.html"]
    outside = re.sub(r'<article class="card project".*?</article>', "", html, flags=re.S)
    outside = re.sub(r"<[^>]+>", " ", outside)
    assert not COUNTED.search(outside)
    inside = re.findall(r'<article class="card project".*?</article>', html, re.S)
    assert any(COUNTED.search(re.sub(r"<[^>]+>", " ", card)) for card in inside)


def test_r7_about_has_at_most_four_bullets_before_details(pages: dict[str, str]) -> None:
    html = pages["index.html"]
    for block in re.split(r'<div class="lang-block" data-lang="(?:en|pt)"', html)[1:]:
        how = block.split('id="how-this-site-works', 1)[1].split("</section>", 1)[0]
        before = how.split("<details", 1)[0]
        prose = before.split('class="panel prose"', 1)[1]
        assert prose.count("<li>") <= 4
