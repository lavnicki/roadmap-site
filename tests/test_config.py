"""Site configuration: the real ``config/site.yaml`` and the optional ``pt`` block."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

from roadmap.config import SiteConfig, SiteConfigPt, load_config

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "config/site.yaml"


def test_real_site_yaml_has_pt_block() -> None:
    cfg = load_config(SITE)
    assert isinstance(cfg.pt, SiteConfigPt)
    assert cfg.pt.headline.strip()
    assert cfg.pt.languages
    assert all(line.strip() for line in cfg.pt.languages)


def test_config_without_pt_loads_with_none() -> None:
    data = yaml.safe_load(SITE.read_text(encoding="utf-8"))
    data.pop("pt")
    cfg = SiteConfig.model_validate(data)
    assert cfg.pt is None


def test_real_headline_states_the_current_role() -> None:
    # Spec evidence-layers R1: no subtitle, no hero prose, no skill chips in the repository.
    cfg = load_config(SITE)
    assert cfg.headline == "Senior Data Engineer" and cfg.pt is not None
    assert cfg.pt.headline == "Senior Data Engineer"
    for removed in ("subtitle", "summary", "platform"):
        assert not hasattr(cfg, removed) and not hasattr(cfg.pt, removed)


def test_real_project_metrics() -> None:
    cfg = load_config(SITE)
    assert cfg.project_metrics == {
        "roadmap-site": {"tests": "site_tests", "evals": "leak_cases"},
        "job-triage-agent": {"tests": "agent_tests", "evals": "agent_eval_cases"},
        "finance-app": {"tests": "finance_tests"},
        "agent-factory": {"tests": "factory_tests"},
    }


@pytest.mark.parametrize("key", ["subtitle", "summary", "platform"])
def test_removed_keys_are_rejected(key: str) -> None:
    value = ["AWS"] if key == "platform" else "x"
    data = yaml.safe_load(SITE.read_text(encoding="utf-8"))
    data[key] = value
    with pytest.raises(ValidationError):
        SiteConfig.model_validate(data)
    data = yaml.safe_load(SITE.read_text(encoding="utf-8"))
    data["pt"][key] = value
    with pytest.raises(ValidationError):
        SiteConfig.model_validate(data)


@pytest.mark.parametrize(
    "headline",
    [
        "Senior Data Platform Engineer",
        "Engenheiro de PLATAFORMA",
        "Infrastructure Lead",
        "Líder de Infraestrutura",
    ],
)
def test_headline_rejects_platform_and_infrastructure(headline: str) -> None:
    data = yaml.safe_load(SITE.read_text(encoding="utf-8"))
    data["headline"] = headline
    with pytest.raises(ValidationError):
        SiteConfig.model_validate(data)
    data = yaml.safe_load(SITE.read_text(encoding="utf-8"))
    data["pt"]["headline"] = headline
    with pytest.raises(ValidationError):
        SiteConfig.model_validate(data)


def test_project_metrics_default_empty_and_validated() -> None:
    data = yaml.safe_load(SITE.read_text(encoding="utf-8"))
    data.pop("project_metrics")
    assert SiteConfig.model_validate(data).project_metrics == {}
    data["project_metrics"] = {"p": {"tests": "not_a_key"}}
    with pytest.raises(ValidationError):
        SiteConfig.model_validate(data)
    data["project_metrics"] = {"p": {"lines": "site_tests"}}
    with pytest.raises(ValidationError):
        SiteConfig.model_validate(data)
    data["project_metrics"] = {"p": {"tests": "site_tests"}}
    assert SiteConfig.model_validate(data).project_metrics == {"p": {"tests": "site_tests"}}


def test_headline_pointing_to_another_role_is_rejected() -> None:
    data = yaml.safe_load(SITE.read_text(encoding="utf-8"))
    data["headline"] = "Senior Data Engineer → Something Else"
    with pytest.raises(ValidationError):
        SiteConfig.model_validate(data)
    data = yaml.safe_load(SITE.read_text(encoding="utf-8"))
    data["pt"]["subtitle"] = "A -> B"
    with pytest.raises(ValidationError):
        SiteConfig.model_validate(data)


def test_goatcounter_code_shape_and_urls() -> None:
    # Spec visit-counter R1, R3.
    data = yaml.safe_load(SITE.read_text(encoding="utf-8"))
    cfg = SiteConfig.model_validate(data)
    assert cfg.count_url == "https://lavnicki.goatcounter.com/count"
    data["goatcounter_code"] = ""
    off = SiteConfig.model_validate(data)
    assert off.count_url == "" and off.count_origin == ""
    for bad in ("Lavnicki", "x.evil.net/a", "a b", "-x"):
        data["goatcounter_code"] = bad
        with pytest.raises(ValidationError):
            SiteConfig.model_validate(data)


@pytest.mark.parametrize(
    "redirects",
    [
        {"cases/a.html": "https://example.com/x.html"},
        {"cases/a.html": "../x.html"},
        {"cases/a.html": "cases/b.html?lang=pt"},
        {"cases/a": "cases/b.html"},
        {"cases/a.html": "cases/a.html"},
    ],
)
def test_redirects_must_be_site_pages(redirects: dict[str, str]) -> None:
    # Spec job-triage-agent R6, ADR-41: a typo cannot send visitors off-site.
    data = yaml.safe_load(SITE.read_text(encoding="utf-8"))
    data["redirects"] = redirects
    with pytest.raises(ValidationError):
        SiteConfig.model_validate(data)
