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


def test_real_headline_states_the_current_role() -> None:
    # Spec data-platform-positioning R1/R2.
    cfg = load_config(SITE)
    assert cfg.headline == "Senior Data Engineer" and cfg.pt is not None
    assert cfg.subtitle == "Data platforms & infrastructure"
    assert cfg.pt.subtitle == "Plataformas de dados e infraestrutura"
    assert cfg.platform[:4] == ["AWS", "Databricks", "Spark", "Terraform"]


def test_headline_pointing_to_another_role_is_rejected() -> None:
    import pytest
    from pydantic import ValidationError

    data = yaml.safe_load(SITE.read_text(encoding="utf-8"))
    data["headline"] = "Senior Data Engineer → Something Else"
    with pytest.raises(ValidationError):
        SiteConfig.model_validate(data)
    data = yaml.safe_load(SITE.read_text(encoding="utf-8"))
    data["pt"]["subtitle"] = "A -> B"
    with pytest.raises(ValidationError):
        SiteConfig.model_validate(data)
