"""Link preview image (spec link-preview, ADR-38)."""

from __future__ import annotations

import datetime
import hashlib
import re
import struct
from pathlib import Path

import pytest

from roadmap.config import load_config
from roadmap.extract import load_fixture
from roadmap.leakscan import PNG_SIGNATURE, Guardrails, scan_png, scan_site_dir
from roadmap.models import PublishedData
from roadmap.parse import parse_sheets
from roadmap.render import render_site
from roadmap.transform import build_published

ROOT = Path(__file__).resolve().parents[1]
CONTENT = ROOT / "tests/fixtures/content"
CONFIG = load_config(ROOT / "tests/fixtures/site.yaml")
PNG = ROOT / "static/og-image.png"
SOURCE = ROOT / "static/og/og-image.svg"
HASH = ROOT / "static/og/og-image.svg.sha256"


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


def _chunks(blob: bytes) -> list[bytes]:
    kinds, pos = [], len(PNG_SIGNATURE)
    while pos < len(blob):
        (length,) = struct.unpack(">I", blob[pos : pos + 4])
        kinds.append(blob[pos + 4 : pos + 8])
        pos += 12 + length
    return kinds


def test_png_is_1200x627_without_metadata() -> None:
    blob = PNG.read_bytes()
    assert blob.startswith(PNG_SIGNATURE)
    assert struct.unpack(">II", blob[16:24]) == (1200, 627)
    assert set(_chunks(blob)) <= {b"IHDR", b"PLTE", b"IDAT", b"IEND"}
    assert scan_png("og-image.png", blob) == []


def test_png_matches_its_reviewed_source() -> None:
    """R4: change the SVG, rerun scripts/og_image.py, commit both."""
    source = SOURCE.read_bytes().replace(b"\r\n", b"\n")
    assert HASH.read_text(encoding="utf-8").strip() == hashlib.sha256(source).hexdigest()


def test_scan_png_rejects_other_files_and_metadata() -> None:
    assert scan_png("og-image.png", b"GIF89a....")
    text_chunk = PNG_SIGNATURE + struct.pack(">I", 4) + b"tEXt" + b"abcd" + b"\0" * 4
    assert "tEXt" in scan_png("og-image.png", text_chunk)[0].message
    assert scan_png("og-image.png", PNG_SIGNATURE)  # truncated


def test_pages_have_preview_tags_and_the_image(data: PublishedData, tmp_path: Path) -> None:
    out = tmp_path / "dist"
    render_site(data, CONFIG, CONTENT, out)
    assert (out / "og-image.png").read_bytes() == PNG.read_bytes()
    for page in ("index.html", "cases/private-proj.html"):
        html = (out / page).read_text(encoding="utf-8")
        assert f'<meta property="og:image" content="{CONFIG.base_url}og-image.png">' in html
        assert '<meta property="og:image:width" content="1200">' in html
        assert '<meta property="og:image:height" content="627">' in html
        assert re.search(r'<meta property="og:image:alt" content="[^"]+">', html)
        assert '<meta name="twitter:card" content="summary_large_image">' in html


def test_scan_accepts_only_the_preview_binary(tmp_path: Path) -> None:
    guardrails = Guardrails()
    (tmp_path / "og-image.png").write_bytes(PNG.read_bytes())
    assert scan_site_dir(tmp_path, [], guardrails) == []
    (tmp_path / "other.png").write_bytes(PNG.read_bytes())
    (tmp_path / "diagrams").mkdir()
    (tmp_path / "diagrams/og-image.png").write_bytes(PNG.read_bytes())
    messages = [i.message for i in scan_site_dir(tmp_path, [], guardrails)]
    assert len(messages) == 2 and all("unexpected file type '.png'" in m for m in messages)
