"""Rasterize the link preview card (spec link-preview, ADR-38).

Dev-only: needs Playwright with Chromium in the running interpreter
(``pip install playwright && playwright install chromium``); it is not a project dependency.

    python scripts/og_image.py

Writes ``static/og-image.png`` (1200x627, metadata stripped) and
``static/og/og-image.svg.sha256`` (sha256 of the source SVG). Review the PNG in the PR.
"""

from __future__ import annotations

import hashlib
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "static/og/og-image.svg"
PNG = ROOT / "static/og-image.png"
HASH = ROOT / "static/og/og-image.svg.sha256"
WIDTH, HEIGHT = 1200, 627
KEEP = {b"IHDR", b"PLTE", b"IDAT", b"IEND"}
SIGNATURE = b"\x89PNG\r\n\x1a\n"


def strip_png(data: bytes) -> bytes:
    """Keep only the chunks needed to draw the image (no text, EXIF, time or color profile)."""
    if not data.startswith(SIGNATURE):
        raise ValueError("not a PNG")
    out, pos = [SIGNATURE], len(SIGNATURE)
    while pos < len(data):
        (length,) = struct.unpack(">I", data[pos : pos + 4])
        kind = data[pos + 4 : pos + 8]
        end = pos + 12 + length
        if kind in KEEP:
            out.append(data[pos:end])
        pos = end
    return b"".join(out)


def source_bytes() -> bytes:
    """The SVG as committed (LF line endings), whatever the checkout's line endings."""
    return SOURCE.read_bytes().replace(b"\r\n", b"\n")


def main() -> None:
    from playwright.sync_api import sync_playwright

    svg = source_bytes()
    html = (
        "<!doctype html><html><body style='margin:0;background:#070b14'>"
        + svg.decode("utf-8")
        + "</body></html>"
    )
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": WIDTH, "height": HEIGHT})
        page.set_content(html)
        raw = page.screenshot(clip={"x": 0, "y": 0, "width": WIDTH, "height": HEIGHT})
        browser.close()
    PNG.write_bytes(strip_png(raw))
    HASH.write_text(hashlib.sha256(svg).hexdigest() + "\n", encoding="utf-8", newline="\n")
    # Sanity check: the IHDR says 1200x627.
    width, height = struct.unpack(">II", PNG.read_bytes()[16:24])
    assert (width, height) == (WIDTH, HEIGHT), (width, height)
    print(
        f"wrote {PNG.relative_to(ROOT)} ({PNG.stat().st_size} bytes) and {HASH.relative_to(ROOT)}"
    )


if __name__ == "__main__":
    main()
