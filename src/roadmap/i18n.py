"""EN/PT-BR string catalog loading and locale-aware formatting helpers."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import yaml

LANGS = ("en", "pt")

_MONTHS_EN = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
_MONTHS_PT = (
    "jan.",
    "fev.",
    "mar.",
    "abr.",
    "mai.",
    "jun.",
    "jul.",
    "ago.",
    "set.",
    "out.",
    "nov.",
    "dez.",
)


def _check_lang(lang: str) -> None:
    if lang not in LANGS:
        raise ValueError(f"unknown language {lang!r}; expected one of {LANGS}")


def load_strings(path: Path) -> dict[str, dict[str, str]]:
    """Load the string catalog and validate it.

    Raises ValueError if a language is missing, key sets differ between languages,
    or a value is not a non-empty string.
    """
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError(f"{path}: expected a mapping of languages")
    missing_langs = [lang for lang in LANGS if not isinstance(raw.get(lang), dict)]
    if missing_langs:
        raise ValueError(f"{path}: missing language(s): {', '.join(missing_langs)}")
    catalog: dict[str, dict[str, str]] = {}
    for lang in LANGS:
        entries: dict[object, object] = raw[lang]
        out: dict[str, str] = {}
        for key, value in entries.items():
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{path}: {lang}.{key} must be a non-empty string")
            out[str(key)] = value
        catalog[lang] = out
    base = set(catalog[LANGS[0]])
    for lang in LANGS[1:]:
        keys = set(catalog[lang])
        if keys != base:
            parts = []
            if base - keys:
                parts.append(f"missing in {lang}: {', '.join(sorted(base - keys))}")
            if keys - base:
                parts.append(f"missing in {LANGS[0]}: {', '.join(sorted(keys - base))}")
            raise ValueError(f"{path}: key sets differ ({'; '.join(parts)})")
    return catalog


def localized(obj: object, field: str, lang: str) -> str:
    """Return ``<field>_pt`` for pt when set and non-empty, else the base ``field``."""
    _check_lang(lang)
    if lang == "pt":
        value = getattr(obj, f"{field}_pt", None)
        if isinstance(value, str) and value:
            return value
    return str(getattr(obj, field))


def fmt_hours(v: float, lang: str) -> str:
    """Format hours with one decimal ("12.0" en, "12,0" pt)."""
    _check_lang(lang)
    text = f"{v:.1f}"
    return text.replace(".", ",") if lang == "pt" else text


def fmt_pct(v: float, lang: str) -> str:
    """Format a percentage with one decimal ("38.5%" en, "38,5%" pt)."""
    _check_lang(lang)
    text = f"{v:.1f}%"
    return text.replace(".", ",") if lang == "pt" else text


def fmt_int(n: int, lang: str) -> str:
    """Format a count with thousands separators ("1,061" en, "1.061" pt)."""
    _check_lang(lang)
    text = f"{n:,}"
    return text.replace(",", ".") if lang == "pt" else text


def fmt_score(ratio: float, lang: str) -> str:
    """Format a 0..1 score as a percentage, without a trailing ".0" ("100%", "97.5%")."""
    text = fmt_pct(100 * ratio, lang)
    return text.replace(".0%", "%").replace(",0%", "%")


def fmt_month_year(d: date, lang: str) -> str:
    """Format a date as abbreviated month and year ("Sep 2026" en, "set. 2026" pt)."""
    _check_lang(lang)
    months = _MONTHS_PT if lang == "pt" else _MONTHS_EN
    return f"{months[d.month - 1]} {d.year}"


HTML_LANG = {"en": "en", "pt": "pt-BR"}


def fmt_day_month(d: date, lang: str) -> str:
    """Format a date as day and abbreviated month ("Dec 28" en, "28 dez." pt)."""
    _check_lang(lang)
    if lang == "pt":
        return f"{d.day} {_MONTHS_PT[d.month - 1]}"
    return f"{_MONTHS_EN[d.month - 1]} {d.day}"


def status_key(status: str) -> str:
    """Catalog key of a status value ("In progress" -> "status.in_progress")."""
    return "status." + status.lower().replace(" ", "_")


def id_for(name: str, lang: str) -> str:
    """Element id for a language block: EN keeps today's ids, PT gets a ``-pt`` suffix (ADR-18)."""
    _check_lang(lang)
    return name if lang == "en" else f"{name}-pt"
