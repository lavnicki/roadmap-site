# public-projects — Design

> Spec: `specs/public-projects/spec.md`. ADR-42..44.

## Components

| File | Change |
|---|---|
| Sheet `Publico` | Two `projeto` rows (`finance-app`, `agent-factory`), their `infra` rows and the `intro-direction` text. |
| `content/cases/finance-app*.md`, `content/cases/agent-factory*.md` | Case texts, EN and PT. |
| `diagrams/{finance-app,agent-factory}.architecture.json`, `static/diagrams/{finance-app,agent-factory}*.svg` | Case diagrams (R7, ADR-12, ADR-36). A case without a diagram file still shows none. |
| `src/roadmap/evidence.py` | The verified snapshot covers every project not hosted here, private or public. |
| `src/roadmap/transform.py` | `case_path` for any project with a case file; evidence links for public GitHub repositories. |
| `src/roadmap/validate.py` | R3. |
| `src/roadmap/metrics.py`, `models.py`, `placeholders.py`, `cli.py` | `roadmap repo-metrics` and its placeholders. |
| `data/repo_metrics.json`, `data/evidence.json` | Committed snapshots. |
| `templates/partials/project_card.html`, `page_case.html` | Case and repository buttons side by side. |

## ADRs

### ADR-42: The verified snapshot also covers other public repositories

- **Context:** ADR-29 checks evidence in this checkout, or by hash for a private repository. A second public repository fits neither: its files are not in the checkout.
- **Options:** (a) fetch the files over the network during the build; (b) clone the repositories in the publish job; (c) reuse `verify-evidence` and its snapshot, and link the claim, since the path is public.
- **Decision:** (c). For a public repository the file must also be tracked by git, not just present on disk. Extends ADR-29.
- **Consequences:** the publish does not depend on other repositories. A file renamed there breaks the link until the next `verify-evidence` run.

### ADR-43: A case file, not a private repository, decides whether there is a case page

- **Context:** case pages existed only for projects without a public URL.
- **Decision:** any public project with `content/cases/<id>.md` gets a case page. The project hosted here has no case file, so its `How it runs` stays on the home page.
- **Consequences:** `infra` rows of a project in another repository without a case file have nowhere to appear, so validation rejects them (R3).

### ADR-44: Counts of other public repositories come from a committed snapshot

- **Context:** ADR-24 solved this for the private agent repository with a fixed model.
- **Options:** (a) extend the agent model; (b) one generic snapshot per project, written by a local command.
- **Decision:** (b). `roadmap repo-metrics --project <id> --repo <checkout>` counts collected tests, ADR headings in `specs/*/design.md`, pull requests merged into the current branch (first-parent history) and, when there is a `learnings/` folder, review findings and blockers. `REPO_KEYS` maps each project to its placeholders.
- **Consequences:** a new project needs an entry in `REPO_KEYS`. The numbers are as old as the snapshot; the publish warns after 30 days, as for the agent.
