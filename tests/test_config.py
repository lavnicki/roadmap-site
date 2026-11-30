"""Site configuration: the real ``config/site.yaml`` and the optional ``pt`` block."""

from __future__ import annotations

from pathlib import Path

import yaml

from roadmap.config import SiteConfig, SiteConfigPt, load_config

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "config/site.yaml"


def test_real_site_yaml_has_pt_block() -> None:
    cfg = load_config(SITE)
    assert isinstance(cfg.pt, SiteConfigPt)
    assert cfg.pt.headline.strip()
    assert cfg.pt.summary.strip()
    assert cfg.pt.languages
    assert all(line.strip() for line in cfg.pt.languages)


def test_config_without_pt_loads_with_none() -> None:
    data = yaml.safe_load(SITE.read_text(encoding="utf-8"))
    data.pop("pt")
    cfg = SiteConfig.model_validate(data)
    assert cfg.pt is None
