"""Theme stylesheet rules (ADR-34): colors as variables, same light blocks, AA contrast."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
CSS = (ROOT / "static/style.css").read_text(encoding="utf-8")

DARK_HEAD = ":root {\n"  # the first :root block holds the dark defaults
LIGHT_MEDIA_HEAD = '@media (prefers-color-scheme: light) {\n  :root:not([data-theme="dark"]) {'
LIGHT_FORCED_HEAD = ':root[data-theme="light"] {'
_DECL = re.compile(r"(--[a-z0-9-]+|color-scheme)\s*:\s*([^;]+);")
_COLOR_LITERAL = re.compile(r"#[0-9a-fA-F]{3,8}\b|\brgba?\(")
# Alpha-only stops inside the backdrop mask are not colors a reader sees.
_MASK_LINE = re.compile(r"^\s*mask-image:")


def _block(head: str) -> str:
    start = CSS.index(head) + len(head)
    return CSS[start : CSS.index("}", start)]


def _vars(head: str) -> dict[str, str]:
    return {k: v.strip() for k, v in _DECL.findall(_block(head))}


DARK = _vars(DARK_HEAD)
LIGHT = _vars(LIGHT_MEDIA_HEAD)


def _theme_blocks_end() -> int:
    forced = CSS.index(LIGHT_FORCED_HEAD)
    return CSS.index("}", forced) + 1


def test_light_blocks_are_identical() -> None:
    assert _vars(LIGHT_MEDIA_HEAD) == _vars(LIGHT_FORCED_HEAD)
    assert LIGHT["color-scheme"] == "light"


def test_theme_label_follows_the_palette_selectors() -> None:
    """The button shows the theme it switches to, with the same selectors as the palette."""
    assert ".theme-to-dark { display: none; }" in CSS
    for sel in (':root:not([data-theme="dark"])', ':root[data-theme="light"]'):
        assert f"{sel} .theme-to-light {{ display: none; }}" in CSS
        assert f"{sel} .theme-to-dark {{ display: inline; }}" in CSS


def test_light_block_overrides_every_dark_variable() -> None:
    assert set(LIGHT) == set(DARK)


def test_no_color_literals_outside_theme_blocks() -> None:
    rest = CSS[_theme_blocks_end() :]
    offenders = [
        line.strip()
        for line in rest.splitlines()
        if _COLOR_LITERAL.search(line) and not _MASK_LINE.match(line)
    ]
    assert offenders == []


def _rgb(value: str) -> tuple[float, float, float]:
    value = value.strip()
    if value.startswith("#"):
        h = value[1:]
        if len(h) == 3:
            h = "".join(c * 2 for c in h)
        return tuple(int(h[i : i + 2], 16) / 255 for i in (0, 2, 4))  # type: ignore[return-value]
    raise ValueError(f"not a solid color: {value}")


def _luminance(value: str) -> float:
    def lin(c: float) -> float:
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

    r, g, b = (lin(c) for c in _rgb(value))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a: str, b: str) -> float:
    la, lb = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def test_contrast_helper_matches_wcag() -> None:
    assert contrast("#000000", "#ffffff") == pytest.approx(21.0)
    assert contrast("#777777", "#ffffff") == pytest.approx(4.48, abs=0.01)


FOREGROUNDS = ["--text", "--text-2", "--muted", "--cyan", "--violet", "--green", "--amber"]
BACKGROUNDS = ["--bg", "--bg-2", "--panel-solid"]
PAIRS = [(fg, bg) for fg in FOREGROUNDS for bg in BACKGROUNDS] + [
    ("--link-hover", "--bg"),
    ("--link-hover", "--panel-solid"),
    ("--on-accent", "--cyan"),
]


@pytest.mark.parametrize("theme", ["dark", "light"])
@pytest.mark.parametrize(("fg", "bg"), PAIRS, ids=lambda v: v)
def test_text_and_status_colors_meet_aa(theme: str, fg: str, bg: str) -> None:
    palette = DARK if theme == "dark" else LIGHT
    ratio = contrast(palette[fg], palette[bg])
    assert ratio >= 4.5, f"{theme}: {fg} on {bg} is {ratio:.2f}:1"


def test_competency_cards_size_to_content() -> None:
    """ADR-37: a competency card does not stretch to the tallest card in its row."""
    assert re.search(r"\.card\.layer\s*\{[^}]*align-self:\s*start", CSS)
    assert re.search(r"\.link-block\s*\{", CSS)
