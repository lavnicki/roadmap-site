"""Tests for roadmap.validate (T5)."""

from __future__ import annotations

import datetime
from pathlib import Path

import pytest

from roadmap.extract import load_fixture
from roadmap.models import CronogramaRow, ParsedSheets, PublicoRow
from roadmap.parse import parse_sheets
from roadmap.validate import check_future_dates, check_modules_mapped, check_publico

FIXTURE = Path(__file__).parent / "fixtures" / "valid.json"
CASES = {"private-proj"}


@pytest.fixture
def parsed() -> ParsedSheets:
    p, issues = parse_sheets(load_fixture(FIXTURE), 2026)
    assert issues == []
    return p


def mutate(rows: list[PublicoRow], id_: str, **kw: object) -> list[PublicoRow]:
    return [r.model_copy(update=kw) if r.id == id_ else r for r in rows]


def where(issues: list) -> list[tuple[str, int | None]]:
    return [(i.rule, i.row) for i in issues]


def test_fixture_clean(parsed: ParsedSheets) -> None:
    assert check_publico(parsed.publico, CASES) == []
    assert check_modules_mapped(parsed.publico, parsed.modules) == []
    assert check_future_dates(parsed.cronograma, datetime.date(2027, 2, 1)) == []


def test_future_dates(parsed: ParsedSheets) -> None:
    today = datetime.date(2027, 1, 5)
    issues = check_future_dates(parsed.cronograma, today)
    expected = [
        r.row
        for r in parsed.cronograma
        if r.date > today + datetime.timedelta(days=1) and r.status != "Planned"
    ]
    assert expected  # the fixture has Done rows after 2027-01-06
    assert [i.row for i in issues] == expected
    assert all(i.rule == "Q2" and i.tab == "Cronograma" for i in issues)


def test_future_dates_tolerates_one_day() -> None:
    row = CronogramaRow(row=5, date=datetime.date(2027, 1, 2), course="X", hours=1.0, status="Done")
    assert check_future_dates([row], datetime.date(2027, 1, 1)) == []
    assert len(check_future_dates([row], datetime.date(2026, 12, 31))) == 1


def test_future_dates_planned_allowed() -> None:
    row = CronogramaRow(
        row=5, date=datetime.date(2030, 1, 2), course="X", hours=1.0, status="Planned"
    )
    assert check_future_dates([row], datetime.date(2027, 1, 1)) == []


def test_duplicate_id(parsed: ParsedSheets) -> None:
    dup = parsed.publico[0].model_copy(update={"row": 99})
    assert where(check_publico([*parsed.publico, dup], CASES)) == [("Q6", 99)]


def test_bad_slug(parsed: ParsedSheets) -> None:
    issues = check_publico(mutate(parsed.publico, "alpha", id="Alpha_1"), CASES)
    assert ("Q6", 5) in where(issues)


def test_empty_id(parsed: ParsedSheets) -> None:
    issues = check_publico(mutate(parsed.publico, "hidden-proj", id=""), CASES)
    assert ("Q6", 11) in where(issues)


def test_repeated_cronograma_key(parsed: ParsedSheets) -> None:
    issues = check_publico(mutate(parsed.publico, "beta", cronograma_key="Curso Alpha"), CASES)
    assert where(issues) == [("Q6", 6)]


def test_empty_nome_en(parsed: ParsedSheets) -> None:
    issues = check_publico(mutate(parsed.publico, "alpha", nome_en=""), CASES)
    assert where(issues) == [("Q5", 5)]


def test_missing_descricao(parsed: ParsedSheets) -> None:
    issues = check_publico(mutate(parsed.publico, "public-proj", descricao_en=None), CASES)
    assert where(issues) == [("Q5", 9)]
    issues = check_publico(mutate(parsed.publico, "data-platforms", descricao_en=None), CASES)
    assert where(issues) == [("Q5", 2)]


def test_no_competencias(parsed: ParsedSheets) -> None:
    issues = check_publico(mutate(parsed.publico, "alpha", competencias=[]), CASES)
    assert where(issues) == [("Q5", 5)]


def test_unknown_competencia(parsed: ParsedSheets) -> None:
    issues = check_publico(mutate(parsed.publico, "alpha", competencias=["nope"]), CASES)
    assert where(issues) == [("Q5", 5)]
    assert "nope" in issues[0].message


def test_unpublished_competencia_is_valid_reference(parsed: ParsedSheets) -> None:
    issues = check_publico(mutate(parsed.publico, "alpha", competencias=["secret-comp"]), CASES)
    assert issues == []


def test_project_without_url_or_case(parsed: ParsedSheets) -> None:
    assert where(check_publico(parsed.publico, set())) == [("Q5", 10)]


def test_non_https_urls(parsed: ParsedSheets) -> None:
    issues = check_publico(mutate(parsed.publico, "public-proj", url="http://x.example"), CASES)
    assert where(issues) == [("Q5", 9)]
    issues = check_publico(mutate(parsed.publico, "delta", credencial_url="ftp://x"), CASES)
    assert where(issues) == [("Q5", 7)]


def test_manual_done_without_hours_is_allowed(parsed: ParsedSheets) -> None:
    assert check_publico(mutate(parsed.publico, "delta", horas_manual=None), CASES) == []


def test_manual_in_progress_hours(parsed: ParsedSheets) -> None:
    rows = mutate(parsed.publico, "delta", status_manual="In progress")
    assert where(check_publico(rows, CASES)) == [("Q5", 7)]  # plain number is ambiguous
    assert check_publico(mutate(rows, "delta", horas_manual=None), CASES) == []
    ok = mutate(rows, "delta", horas_manual=105.0, horas_manual_total=384.0)
    assert check_publico(ok, CASES) == []
    over = mutate(rows, "delta", horas_manual=400.0, horas_manual_total=384.0)
    assert where(check_publico(over, CASES)) == [("Q5", 7)]
    done_with_total = mutate(ok, "delta", status_manual="Done")
    assert where(check_publico(done_with_total, CASES)) == [("Q5", 7)]


def test_modulo_unknown_pai(parsed: ParsedSheets) -> None:
    issues = check_publico(mutate(parsed.publico, "alpha-m1", pai="zzz"), CASES)
    assert where(issues) == [("Q5", 12)]


def test_modulo_pai_not_a_course(parsed: ParsedSheets) -> None:
    issues = check_publico(mutate(parsed.publico, "alpha-m1", pai="data-platforms"), CASES)
    assert where(issues) == [("Q5", 12)]


def test_modulo_bad_id(parsed: ParsedSheets) -> None:
    issues = check_publico(mutate(parsed.publico, "alpha-m1", id="alpha-x1"), CASES)
    assert where(issues) == [("Q5", 12)]


def test_unpublished_rows_skip_q5(parsed: ParsedSheets) -> None:
    rows = mutate(parsed.publico, "gamma", nome_en="", competencias=[], url="http://x")
    assert check_publico(rows, CASES) == []


def test_modules_mapped(parsed: ParsedSheets) -> None:
    rows = mutate(parsed.publico, "alpha-m2", id="alpha-m9")
    issues = check_modules_mapped(rows, parsed.modules)
    assert [(i.tab, i.rule, i.row) for i in issues] == [("Publico", "Q5", 13)]


def test_modules_mapped_skips_nonmatching_ids(parsed: ParsedSheets) -> None:
    rows = mutate(parsed.publico, "alpha-m2", id="weird")
    assert check_modules_mapped(rows, parsed.modules) == []


def test_public_competency_needs_a_kind(parsed: ParsedSheets) -> None:
    rows = mutate(parsed.publico, "data-platforms", tipo_competencia=None)
    issues = check_publico(rows, {"private-proj"})
    # Its evidencia rows also lose their experience parent; only the kind message is checked here.
    assert [(i.rule, i.message) for i in issues if i.message.startswith("competencia")] == [
        (
            "Q5",
            "competencia 'data-platforms' needs tipo_competencia "
            "(experience, practice or learning)",
        )
    ]


def test_unpublished_competency_may_have_no_kind(parsed: ParsedSheets) -> None:
    rows = mutate(parsed.publico, "secret-comp", tipo_competencia=None)
    assert check_publico(rows, {"private-proj"}) == []


def test_kind_only_on_competencies(parsed: ParsedSheets) -> None:
    rows = mutate(parsed.publico, "alpha", tipo_competencia="learning")
    issues = check_publico(rows, {"private-proj"})
    assert [i.message for i in issues] == ["curso 'alpha' must leave tipo_competencia empty"]


# --- evidence layers (T3): fictitious rows only ---


def lrow(tipo: str, id_: str, n: int, **kw: object) -> PublicoRow:
    base: dict[str, object] = {
        "row": n,
        "tipo": tipo,
        "id": id_,
        "publicar": True,
        "ordem": n,
        "nome_en": f"Example {id_}",
        "descricao_en": None,
        "competencias": [],
        "provedor": None,
        "cronograma_key": None,
        "url": None,
        "credencial_url": None,
        "stack": [],
        "pai": None,
        "status_manual": None,
        "horas_manual": None,
    }
    base.update(kw)
    return PublicoRow(**base)  # type: ignore[arg-type]


def messages(rows: list[PublicoRow], layers: bool = False) -> list[str]:
    issues = check_publico(rows, set(), layers)
    assert all(i.rule == "Q5" for i in issues)
    return [i.message for i in issues]


def base_layer_rows() -> list[PublicoRow]:
    return [
        lrow(
            "competencia",
            "example-exp",
            2,
            descricao_en="Example work.",
            tipo_competencia="experience",
        ),
        lrow("evidencia", "example-ev", 3, pai="example-exp"),
        lrow(
            "projeto",
            "example-proj",
            4,
            url="https://example.com/r",
            descricao_en="Example.",
            competencias=["example-exp"],
        ),
        lrow(
            "infra",
            "example-infra",
            5,
            pai="example-proj",
            aspecto="deploy",
            evidencia="ops/example.tf",
        ),
        lrow("perfil", "intro-work", 6, descricao_en="Example work sentence."),
        lrow("perfil", "intro-direction", 7, descricao_en="Example direction sentence."),
        lrow("perfil", "meta", 8, descricao_en="Example meta sentence."),
        lrow("skill", "example-skill", 9),
    ]


def test_layer_rows_clean() -> None:
    assert messages(base_layer_rows(), layers=True) == []


def test_practice_kind_is_valid() -> None:
    rows = [
        lrow("competencia", "example-p", 2, descricao_en="Example.", tipo_competencia="practice")
    ]
    assert messages(rows) == []


def test_evidencia_pai_must_be_experience() -> None:
    rows = base_layer_rows()
    assert messages(mutate(rows, "example-ev", pai="example-proj")) == [
        "evidencia 'example-ev' pai must be a public experience competencia"
    ]
    assert messages(mutate(rows, "example-ev", pai=None)) != []
    learning = mutate(rows, "example-exp", tipo_competencia="learning")
    assert messages(learning) != []


def test_evidencia_needs_nome_en() -> None:
    assert messages(mutate(base_layer_rows(), "example-ev", nome_en="")) == [
        "evidencia 'example-ev' has empty nome_en"
    ]


def test_infra_pai_must_be_public_project() -> None:
    rows = base_layer_rows()
    assert messages(mutate(rows, "example-infra", pai="example-exp")) == [
        "infra 'example-infra' pai must be a public projeto"
    ]
    hidden = mutate(rows, "example-proj", publicar=False)
    assert messages(hidden) == ["infra 'example-infra' pai must be a public projeto"]


def test_infra_needs_aspecto_and_evidencia() -> None:
    rows = base_layer_rows()
    assert messages(mutate(rows, "example-infra", aspecto=None)) == [
        "infra 'example-infra' needs aspecto"
    ]
    assert messages(mutate(rows, "example-infra", evidencia=None)) == [
        "infra 'example-infra' needs evidencia"
    ]


@pytest.mark.parametrize("path", ["/abs/example.tf", "a\\b.tf", "a/../b.tf", " a.tf"])
def test_infra_evidencia_must_be_safe_path(path: str) -> None:
    out = messages(mutate(base_layer_rows(), "example-infra", evidencia=path))
    assert out == ["infra 'example-infra' evidencia must be a safe relative path"]


@pytest.mark.parametrize(
    "text", ["Planned deploy", "Coming soon", "Will scale", "Em breve", "Planejado", "Futuro"]
)
def test_infra_text_must_not_look_planned(text: str) -> None:
    out = messages(mutate(base_layer_rows(), "example-infra", nome_en=text))
    assert out == ["infra 'example-infra' nome_en describes something planned, not built"]
    out_pt = messages(mutate(base_layer_rows(), "example-infra", nome_pt=text))
    assert out_pt == ["infra 'example-infra' nome_pt describes something planned, not built"]


def test_perfil_id_must_be_known() -> None:
    rows = [*base_layer_rows(), lrow("perfil", "intro-other", 10, descricao_en="Example.")]
    assert messages(rows) == [
        "perfil 'intro-other' id must be one of intro-work, intro-direction, meta"
    ]


def test_perfil_needs_descricao_en() -> None:
    rows = mutate(base_layer_rows(), "intro-work", descricao_en=None)
    assert messages(rows) == ["perfil 'intro-work' has empty descricao_en"]


@pytest.mark.parametrize("col", ["descricao_en", "descricao_pt"])
@pytest.mark.parametrize("word", ["platform", "Plataforma", "infrastructure", "infraestrutura"])
def test_meta_must_not_mention_platform(col: str, word: str) -> None:
    rows = mutate(base_layer_rows(), "meta", **{col: f"Example {word} sentence."})
    assert messages(rows) == [f"perfil 'meta' {col} must not mention platform or infrastructure"]
    other = mutate(base_layer_rows(), "intro-work", **{col: f"Example {word} sentence."})
    assert messages(other) == []


@pytest.mark.parametrize(
    ("id_", "col"),
    [
        ("intro-work", "descricao_pt"),
        ("example-ev", "nome_en"),
        ("example-ev", "nome_pt"),
        ("example-skill", "nome_en"),
        ("example-exp", "descricao_en"),
        ("example-exp", "descricao_pt"),
    ],
)
def test_work_layer_must_not_mention_streaming(id_: str, col: str) -> None:
    rows = mutate(base_layer_rows(), id_, **{col: "Example Streaming sentence."})
    out = messages(rows)
    assert len(out) == 1
    assert out[0].endswith(f"{col} must not mention streaming")


def test_streaming_allowed_outside_work_layer() -> None:
    rows = mutate(base_layer_rows(), "example-proj", descricao_en="Example streaming sentence.")
    assert messages(rows) == []
    learning = [
        lrow(
            "competencia",
            "example-l",
            2,
            descricao_en="Example streaming.",
            tipo_competencia="learning",
        )
    ]
    assert messages(learning) == []


def test_demo_url_must_be_https() -> None:
    rows = base_layer_rows()
    assert messages(mutate(rows, "example-proj", demo_url="https://example.com/demo")) == []
    assert messages(mutate(rows, "example-proj", demo_url="http://example.com/demo")) == [
        "projeto 'example-proj' demo_url must start with https://"
    ]


def test_column_scope() -> None:
    rows = base_layer_rows()
    assert messages(mutate(rows, "example-ev", evidencia="x.tf")) == [
        "evidencia 'example-ev' must leave evidencia empty"
    ]
    assert messages(mutate(rows, "example-ev", aspecto="deploy")) == [
        "evidencia 'example-ev' must leave aspecto empty"
    ]
    assert messages(mutate(rows, "example-ev", demo_url="https://example.com")) == [
        "evidencia 'example-ev' must leave demo_url empty"
    ]


def test_layers_checks_silent_when_disabled() -> None:
    rows = [
        lrow(
            "competencia", "example-exp", 3, descricao_en="Example.", tipo_competencia="experience"
        )
    ]
    assert messages(rows, layers=False) == []
    assert len(messages(rows, layers=True)) == 5  # 3 profile rows, 0 evidencia, no skill


def test_layers_missing_profile_rows() -> None:
    rows = [r for r in base_layer_rows() if r.id != "meta"]
    issues = check_publico(rows, set(), True)
    assert [(i.row, i.message) for i in issues] == [
        (None, "perfil 'meta' is missing or not public")
    ]
    hidden = mutate(base_layer_rows(), "meta", publicar=False)
    assert messages(hidden, layers=True) == ["perfil 'meta' is missing or not public"]


def test_layers_experience_needs_one_to_four_evidencia() -> None:
    rows = [r for r in base_layer_rows() if r.tipo != "evidencia"]
    assert messages(rows, layers=True) == [
        "competencia 'example-exp' needs 1 to 4 evidencia rows, has 0"
    ]

    def evidence(n: int) -> list[PublicoRow]:
        return [lrow("evidencia", f"example-e{i}", 20 + i, pai="example-exp") for i in range(n)]

    assert messages([*rows, *evidence(5)], layers=True) == [
        "competencia 'example-exp' needs 1 to 4 evidencia rows, has 5"
    ]
    assert messages([*rows, *evidence(4)], layers=True) == []
    assert messages(rows, layers=False) == []


def test_layers_need_a_skill() -> None:
    rows = [r for r in base_layer_rows() if r.tipo != "skill"]
    assert messages(rows, layers=True) == ["no public skill row"]
    assert messages(rows, layers=False) == []


def test_job_platform_in_private_project_text() -> None:
    private = mutate(base_layer_rows(), "example-proj", url=None)
    assert messages(private) == ["projeto 'example-proj' has no url and no case file"]
    named = mutate(private, "example-proj", descricao_en="Reads Linkedin postings.")
    out = messages(named)
    assert "projeto 'example-proj' names a job platform" in out
    assert all("inkedin" not in m for m in out)
    infra = mutate(named, "example-infra", nome_pt="Fila do Gupy")
    assert "infra 'example-infra' names a job platform" in messages(infra)


def test_job_platform_allowed_with_public_repo() -> None:
    rows = mutate(base_layer_rows(), "example-proj", descricao_en="Reads Linkedin postings.")
    assert messages(rows) == []
    assert messages(mutate(rows, "example-infra", nome_en="Gupy queue")) == []


def test_job_platform_whole_word_only() -> None:
    from roadmap.content_rules import find_job_platforms

    assert find_job_platforms("Uses LEVER and Indeed.") == ["lever", "indeed"]
    assert find_job_platforms("Leverage the data.") == []


def test_claims_of_a_project_hosted_elsewhere_need_a_case_page() -> None:
    # ADR-43: without a case page nothing on the site would show these claims.
    rows, here = base_layer_rows(), "https://example.com/r"

    def found(case_ids: set[str], repo_url: str) -> list[str]:
        return [
            i.message
            for i in check_publico(rows, case_ids, repo_url=repo_url)
            if "no case file" in i.message
        ]

    assert found(set(), "https://example.com/site") == [
        "infra 'example-infra': projeto 'example-proj' is hosted elsewhere, has no case file"
    ]
    assert found({"example-proj"}, "https://example.com/site") == []
    assert found(set(), here) == []
