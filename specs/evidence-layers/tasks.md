# Evidence layers — Tasks

Conventions: run `pytest`, `ruff check .` and `ruff format --check .` before each commit. Commit as
`feat(layers): ... (Tn)`. Tests and fixtures use fictitious text only (e.g. "Example work sentence.",
`.github/workflows/example.yml`); never real profile text, real private paths, client or employer names, or
forbidden terms. Every new user-facing string exists in EN and PT in `config/strings.yaml`.

- [x] **T1 Spec, design and tasks** — covers [all] — tier: main session
  - files: `specs/evidence-layers/{spec,design,tasks}.md`
  - done when: approved by the owner (2026-12-01)

- [x] **T2 Parse the 21-column `Publico` header** — covers [R2, R3, R5, R6, R8] — tier: standard
  - files: `src/roadmap/extract.py` (range `Publico!A1:U`), `src/roadmap/parse.py`, `src/roadmap/models.py`
    (`PublicoRow` only), `tests/test_parse.py`, `tests/test_extract.py`, `docs/publico-template.csv`
  - inputs/outputs: `PUBLICO_HEADER` gains `evidencia`, `aspecto`, `demo_url` (S, T, U); the current 18-column
    header joins `_PUBLICO_HEADERS_LEGACY`. `_TIPOS` adds `perfil`, `evidencia`, `skill`, `infra`; `_KINDS` adds
    `practice`. `PublicoRow` gains `evidencia: str | None = None`, `aspecto: Literal["where", "provisioning",
    "deploy", "permissions", "failure"] | None = None`, `demo_url: str | None = None`; `tipo` and
    `tipo_competencia` Literals extended. Invalid `aspecto` → Q5 parse issue (same pattern as
    `tipo_competencia`). Expose `ParsedSheets.layers_enabled: bool` = header is the 21-column one.
  - follow: ADR-28, ADR-29, ADR-30
  - do not touch: validation rules, transform, templates
  - done when: both headers parse; new fields and tipos round-trip; the template CSV has the 21 columns and one
    fictitious row per new tipo — test: `pytest tests/test_parse.py tests/test_extract.py`

- [x] **T3 Validation rules for layers** — covers [R1, R2, R3, R6] — tier: standard — (depends on T2)
  - files: `src/roadmap/validate.py` (`check_publico` gets `layers_enabled: bool` and `project_hosts:
    dict[str, Literal["this", "private"]]`), callers in `src/roadmap/cli.py`, `tests/test_validate.py`
  - rules (all Q5, messages quote the row's tipo and id, never the `evidencia` value):
    - public `competencia`: `tipo_competencia` in `experience | practice | learning` (message updated).
    - `evidencia`: `pai` is a public `experience` competency; `nome_en` non-empty.
    - `infra`: `pai` is a public `projeto`; `aspecto` and `evidencia` set; `evidencia` is relative (no leading
      `/`, no `\`, no `..` segment); `nome_en`/`nome_pt` do not match
      `\b(planned|coming soon|soon|will|upcoming|em breve|planejad\w*|futur\w*)\b` (case-insensitive).
    - `perfil`: id in `intro-work | intro-direction | meta`; `descricao_en` non-empty; for `meta`, `descricao_*`
      must not match `platform|plataforma|infrastructure|infraestrutura` (case-insensitive).
    - Work-layer text (`perfil`, `evidencia`, `skill` rows and `descricao_*` of `experience` competencies) must
      not contain `streaming` (case-insensitive).
    - `projeto` `demo_url`, when set, starts with `https://`.
    - `tipo_competencia` only on `competencia`; `evidencia`/`aspecto` only on `infra`; `demo_url` only on `projeto`.
    - Only when `layers_enabled`: the three `perfil` ids exist and are public; each public `experience`
      competency has 1–4 public `evidencia` rows; at least one public `skill` row.
    - Job-platform names: move the list from `tests/test_content.py` into `src/roadmap/content_rules.py`
      (`JOB_PLATFORMS: tuple[str, ...]`); `infra` and `projeto` rows of a project without `url` must not contain
      any of them (whole word, case-insensitive). `tests/test_content.py` imports the same tuple.
  - follow: ADR-28, ADR-29, ADR-30
  - do not touch: the leak scanner, `config/guardrails.yaml`
  - done when: one passing and one failing test per rule; rules requiring rows are silent with the 18-column
    header — test: `pytest tests/test_validate.py tests/test_content.py`

- [x] **T4 Evidence check and `verify-evidence`** — covers [R6] — tier: strong — (depends on T2)
  - files: `src/roadmap/evidence.py` (new), `src/roadmap/cli.py`, `data/evidence.json` (new, empty structure
    `{"projects": {}}`), `tests/test_evidence.py` (new),
    `.gitattributes` if needed for LF
  - inputs/outputs:
    - `evidence_hash(row_id: str, path: str) -> str` = sha256 hex of `f"{row_id}\n{path}"` (UTF-8).
    - `check_public(rows, repo_root: Path) -> list[Issue]`: for public `infra` rows whose project `url` equals
      `config.repo_url`, the path must be a file tracked by git (`git ls-files --error-unmatch`); a project with
      another `https://` url → Q5 "evidence for external repositories is not supported".
    - `check_private(rows, snapshot: dict) -> list[Issue]`: for public `infra` rows of a project without `url`,
      `snapshot["projects"][project][row_id] == evidence_hash(row_id, path)`, else Q5
      `infra '<id>' has no verified evidence; run roadmap verify-evidence`.
    - `verify_private(rows, project_id, repo: Path) -> dict`: checks every public `infra` row of that project
      exists as a file under `repo` (resolved path stays inside `repo`), returns the snapshot with
      `projects[<id>] = {"rows": {...}, "generated_at": today, "source_commit": git -C repo rev-parse --short HEAD}`. Missing file → error
      naming the row id only, exit 1, nothing written.
    - CLI: `roadmap verify-evidence --project <id> --repo <path> [--source sheets|fixture --fixture F]
      [--out data/evidence.json]`; writes sorted JSON, LF, `ensure_ascii=False`, indent 2; other projects'
      entries are kept.
    - `_build` runs both checks after validation and before the snapshot write; issues block like any other.
  - follow: ADR-29
  - do not touch: `audit.py`, `leakscan.py`
  - done when: tests with temp git repos cover: tracked file ok, missing file, untracked file, `..` path, private
    hash match/mismatch/missing, `verify_private` writes nothing on error, and no message or output contains the
    path string — test: `pytest tests/test_evidence.py tests/test_cli.py`

- [x] **T5 Published model v3 and transform** — covers [R2, R3, R4, R5, R6, R8] — tier: standard — (depends on T3, T4)
  - files: `src/roadmap/models.py`, `src/roadmap/transform.py`, `src/roadmap/config.py`, `config/site.yaml`,
    `tests/fixtures/site.yaml`, `tests/fixtures/valid.json` (add fictitious rows for every new tipo, switch to the
    21-column header), `tests/fixtures/expected_published.json`, `tests/test_transform.py`, `tests/test_models.py`,
    `tests/test_config.py`
  - inputs/outputs: as in `design.md` (Data model). `Competency.kind` adds `practice`; `evidence: list[Bullet]`
    from `evidencia` rows (ordered by `ordem`); `practice_links: list[str]` = ids of linked projects that have at
    least one public `infra` row. `Project` adds `demo_url`, `infra: list[InfraClaim]` (ordered by aspect in the
    order where, provisioning, deploy, permissions, failure, then `ordem`), `tests`, `eval_cases`.
    `InfraClaim.evidence_url` = `f"{repo_url}/blob/main/{path}"` for this repository, else `None`.
    `Profile` per design; `skills` = public `skill` rows by `ordem`. `SiteConfig` (and `SiteConfigPt`) drop
    `summary`, `subtitle`, `platform`; add `project_metrics: dict[str, dict[Literal["tests", "evals"], str]]`
    whose values must be keys of `placeholders.KEYS`. Headline validator also rejects `platform` and
    `infrastructure`. `PublishedData.schema_version` = 3 with the v2→v3 `model_validator(mode="before")`.
    `pct` is `None` for `experience` and `practice`.
  - follow: ADR-28, ADR-30, ADR-31
  - do not touch: templates (T7, T8), metrics (T6)
  - done when: fixture build produces the expected v3 snapshot; a v2 snapshot loads as `previous` — test:
    `pytest tests/test_transform.py tests/test_models.py tests/test_config.py`

- [x] **T6 Remove aggregates and the Actions API** — covers [R4] — tier: standard — (depends on T5)
  - files: `src/roadmap/metrics.py` (remove `fetch_operations`, `operations_or_previous`, `days_in_operation`,
    `count_tasks_since_launch` and their use), `src/roadmap/placeholders.py` (`KEYS` per design),
    `src/roadmap/cli.py` (no operations fetch; no `GITHUB_TOKEN` use), `.github/workflows/publish.yml` (build
    job without `actions: read`), `tests/test_metrics.py`, `tests/test_placeholders.py`, `tests/test_cli.py`,
    `tests/fixtures/specs/` if only used by the removed counter
  - follow: ADR-31
  - do not touch: the deploy job, the snapshot commit step
  - done when: no reference to `operations`, `deploys_succeeded`, `days_in_operation`, `tasks_since_launch`,
    `projects_published`, `tests_total`, `eval_cases_total` in `src/`, `templates/`, `config/`, `content/` —
    test: `pytest` and `rg -n "days_in_operation|deploys_succeeded|tasks_since_launch|tests_total|eval_cases_total|projects_published" src templates config content` returns nothing

- [x] **T7 Hero and page metadata** — covers [R1, R2, R5] — tier: standard — (depends on T5)
  - files: `templates/partials/hero.html`, `templates/base.html`, `src/roadmap/render.py` (`_profile`,
    `_page_title`), `config/strings.yaml`, `static/*.css` only for the new list, `tests/test_render.py`
  - inputs/outputs: hero = prompt line with `lucas@roadmap` (was `lucas@data-platform`), name, headline, two
    paragraphs (`intro_work`, `intro_direction`, PT variants with EN fallback), links, languages, `At work` list
    (`hero.at_work` EN "At work" / PT "No trabalho"). No KPI block. `<title>` = `"{name} — {headline}"`;
    `meta description` and `og:description` = `meta` (PT on the PT page). Empty intro texts → paragraph omitted.
    Remove strings `hero.kpi.*` and `hero.platform_label`.
  - follow: ADR-30, ADR-31
  - do not touch: `static/lang.js`, the CSP
  - done when: render tests assert headline, both paragraphs, the `At work` list in order, no `class="kpis"`, and
    title/meta/og without "platform"/"infrastructure" — test: `pytest tests/test_render.py -k hero`

- [x] **T8 Cards, case page and How it runs** — covers [R3, R4, R6, R8] — tier: standard — (depends on T5)
  - files: `templates/partials/competency_card.html`, `templates/partials/project_card.html`,
    `templates/partials/page_case.html`, `templates/partials/how_it_works.html`, new
    `templates/partials/how_it_runs.html` (macro taking a project and an anchor id), `config/strings.yaml`,
    `tests/test_render.py`
  - inputs/outputs:
    - Competency: status label `competency.kind.<kind>` = EN `Production experience` / `Practicing in personal
      projects` / `Ongoing study`, PT `Experiência em produção` / `Praticando em projetos pessoais` / `Estudo
      contínuo`. `experience`: evidence `<ul>`, courses under the "deepening" heading with course hours/status, no
      meter. `practice`: no meter; heading `competency.evidence_projects` ("Where it runs" / "Onde roda") with one
      link per `practice_links` id: the site → `#how-it-runs-roadmap-site` (index, `sid` for PT), a project with a
      case → `cases/<id>.html#how-it-runs`. `learning`: as today.
    - Project card: stack as `Built with` list (`project.built_with`); counts line `{tests} tests · {evals} eval
      cases` (PT `testes`, `casos de eval`) when set; `Live demo` button (`project.demo`) when `demo_url`; `How it
      runs` link when `infra` is non-empty.
    - Case page: section `<h2 id="how-it-runs">How it runs</h2>` rendered from `project.infra` after the case
      Markdown and before the diagram; claims grouped by aspect with headings `infra.aspect.<aspect>` (EN: Where it
      runs, Provisioning, Deploy, Permissions, On failure; PT: Onde roda, Provisionamento, Deploy, Permissões,
      Em caso de falha); a claim with `evidence_url` ends with an `evidence` link.
    - Home `how_it_works.html`: after `about_html`, `<details id="how-it-runs-roadmap-site">` with summary
      `How it runs` and the same macro; diagram stays last.
  - follow: ADR-28, ADR-29, ADR-31
  - do not touch: `about*.md` (T9)
  - done when: render tests assert per-kind labels, no `<progress>`/meter on experience and practice cards,
    practice links resolve to existing ids on both pages, counts only inside project cards, demo link, evidence
    links point to `.../blob/main/...` — test: `pytest tests/test_render.py`

- [x] **T9 Texts in the repository (CR-7)** — covers [R6, R7] — tier: main session — (depends on T8)
  - files: `content/about.md`, `content/about.pt.md`, `content/cases/job-search-agent.md` and `.pt.md` (remove the
    hand-written `## How it runs` / `## Como roda` section; it now comes from the sheet), `tests/test_content.py`
  - inputs/outputs: about = one paragraph + at most 4 bullets (allowlist; leak scanner tested with
    `{leak_cases}` labelled cases at `{leak_precision}`/`{leak_recall}`; fail-closed deploy keeps the previous
    version; infrastructure in one line pointing to "How it runs") + one sentence: the code was written with AI
    coding agents; the owner wrote the specification and design and reviewed every change. Built-here wording
    only ("This site…"). New test: `about*.md` have at most 4 list items and no heading matching
    `change management|observability|gestão de mudanças|observabilidade`.
  - follow: ADR-32
  - do not touch: templates
  - done when: — test: `pytest tests/test_content.py`

- [x] **T10 Acceptance tests on the built fixture** — covers [R1, R4, R7] — tier: standard — (depends on T7, T8, T9)
  - files: `tests/test_acceptance.py` (new)
  - inputs/outputs: build the fixture into a temp dir; for `index.html` and `cases/*.html`: headline, `<title>`,
    `meta[name=description]`, `og:title`, `og:description` contain neither `platform` nor `infrastructure`;
    the text has no `days in operation`, `dias em operação`, `deploys`; numbers next to `tests`/`eval cases` occur
    only inside `article.project` elements; the about section has ≤ 4 `<li>` before the `<details>`.
  - do not touch: production code
  - done when: — test: `pytest tests/test_acceptance.py`

- [x] **T11 Diagram without deploy counts** — covers [R4] — tier: main session — (depends on T6)
  - files: `diagrams/roadmap-site.architecture.json` (node `metrics` sublabel `tests, evals`), Archify
    `finalize` into `.archify/`, `export-svg.mjs ... dark` → `static/diagrams/roadmap-site.svg`, and
    `docs/assets/roadmap-site-light.svg` if the README uses it
  - follow: ADR-12, ADR-31
  - done when: the SVG has no "deploys"; diagram tests green — test: `pytest tests/test_leak_evals.py tests/test_render.py`

- [x] **T12 README and superseded notes** — covers [all] — tier: light — (depends on T6, T8)
  - files: `README.md` (columns S–U, new tipos, `verify-evidence`, no KPIs/Actions API), a status note at the top
    of `specs/derived-numbers/spec.md` and `design.md` ("R1, R3, R4, R7 and ADR-22, ADR-26 superseded by
    `specs/evidence-layers`")
  - do not touch: anything else
  - done when: — test: `pytest` (README-based tests, if any) and manual read

- [x] **T13 Sheet and private evidence (owner)** — covers [R2, R3, R5, R6, R8] — tier: manual (owner)
  - Add columns S–U and the rows proposed by the main session; re-run `roadmap verify-evidence --project
    job-search-agent --repo <agent checkout>` and commit `data/evidence.json`.
  - done when: a local `roadmap build --source sheets` passes with the 21-column header

- [x] **T14 Pre-deploy review and deploy** — covers [all] — tier: main session — (depends on T2–T13)
  - Full suite, `roadmap eval-leaks`, local build against the sheet; show the owner the diff of every public text,
    each sentence tagged Work / Built here / Learning; after approval, publish and check the live site in EN and PT.
  - done when: owner approves the diff; publish and audit green; success metric 1–4 checked on the live site

- [x] **T15 Repository audit accepts reserved example domains** — covers [NFR Confidentiality] — tier: main session
  - files: `src/roadmap/leakscan.py` (`RESERVED_EXAMPLE_EMAILS`, `REPO_CONTENT_ALLOWED_EMAILS`), `src/roadmap/audit.py`,
    `tests/test_audit.py`
  - follow: ADR-33
  - done when: reserved-domain addresses pass `audit-repo`; other addresses and reserved-domain commit authors
    are still reported — test: `pytest tests/test_audit.py`, `roadmap eval-leaks`, `roadmap audit-repo --strict-authors`

- [x] **T16 Practice links as blocks; competency cards sized to content** — covers [R3] — tier: main session
  - files: `templates/partials/competency_card.html`, `static/style.css`, `tests/test_render.py`, `tests/test_style.py`
  - follow: ADR-37
  - done when: practice links render as `a.link-block` with the title and the `How it runs` hint in EN and PT;
    `.card.layer` has `align-self: start`; `.card-head` wraps so a long status pill stays inside the card —
    test: `pytest tests/test_render.py tests/test_style.py`

- [x] **T17 Demo link reads "Try the demo"** — covers [R8] — tier: main session
  - files: `config/strings.yaml` (`project.demo` EN/PT), `tests/test_render.py`
  - done when: card and case page show `Try the demo` / `Testar a demo`; no `Live demo` left in templates or
    strings — test: `pytest tests/test_render.py`

- [x] **T18 Agent case and diagram without Ollama** — covers [R5, NFR Bilingual] — tier: main session
  - files: `content/cases/job-search-agent.md`, `content/cases/job-search-agent.pt.md`,
    `diagrams/job-search-agent.architecture.json` (node `llm` sublabel), `static/diagrams/job-search-agent.svg`,
    `static/diagrams/job-search-agent-light.svg`; sheet row `job-search-agent` (F, L, Q) updated by the main
    session on 2026-12-01: the agent scores with Claude via Claude Code (subscription) or the API.
  - follow: ADR-12
  - done when: no "Ollama" in content, diagrams or the published snapshot after the next publish —
    test: `pytest`, `roadmap eval-leaks`

- [x] **T19 Project card "How it runs" as a button** — covers [R3, R6] — tier: main session
  - files: `templates/partials/project_card.html`, `tests/test_render.py`
  - follow: ADR-37
  - done when: both project cards render `How it runs` as `a.button` in EN and PT — test: `pytest tests/test_render.py`

- [x] **T20 README ready for visitors** — covers [NFR Static HTML, docs] — tier: main session
  - files: `README.md` (live-site link at the top; the fixture build command gains `--evidence
    tests/fixtures/evidence.json`, without which it failed validation; the pipeline diagram says "derived numbers",
    not "aggregates" (ADR-31); the stale "Status: Work in progress" section is removed), `tests/test_readme.py` (new)
  - done when: the README's fixture command builds the site as written — test: `pytest tests/test_readme.py`

## Count per tier

standard 7 (T2, T3, T5, T6, T7, T8, T10) · strong 1 (T4) · light 1 (T12) · main session 10 (T1, T9, T11, T14, T15, T16, T17, T18, T19, T20) ·
manual owner 1 (T13).
