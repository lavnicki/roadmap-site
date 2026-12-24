# public-projects — Spec

> Status: approved, 2026-12-24 (owner asked to add the finance app and the agent factory to the site). ADR-42..44 (see `design.md`).

## Problem

Two projects of the owner now have their own public repositories: a personal finance app, in production, and the software factory of AI agents that builds it. The site knows only two kinds of project: the one hosted in this repository and one whose repository is private. A project in another public repository can show a card and a link, but no case page, no `How it runs` claims (the build rejects them) and no derived counts.

## Goal and success metric

Goal: a project in another public repository gets the same treatment as the others, under the same rules.

Success metric (all of them):

1. The live site shows both projects in English and Portuguese, each with a card, a case page and a `How it runs` section.
2. Every infrastructure claim of both projects links to a file that exists on `main` in its repository.
3. No count about them is typed by hand.
4. `pytest`, `roadmap eval-leaks`, the publish and the audit stay green.

## Requirements

- **R1 Case page for a public repository**: Given a public project with a repository URL and a file `content/cases/<id>.md`, then its case page is published, its card links to both the case and the repository, and the case page links to the repository. Without the file, the card stays as today.
- **R2 Linked evidence**: Given an `infra` row of a project in another public GitHub repository, when its id and path match the verified snapshot, then the claim links to the file on that repository's `main`; when they do not match, then the build fails.
- **R3 Claims need a page**: Given `infra` rows of a project in another repository that has no case file, then validation fails, because nothing would show them.
- **R4 Derived counts**: Given the committed counts snapshot of a project, then its card and texts use those counts through placeholders; a placeholder without a value fails the build. The publish run warns when the snapshot is older than 30 days.
- **R5 Finance app content**: the copy says what the app does and how it is built and run. It never shows amounts, banks, accounts or any other financial data of the owner, and it says which parts are not built.
- **R6 Factory content**: the copy describes roles, gates and autonomy levels, and says what the review did not catch.
- **R7 Diagrams** (added 2026-12-24, owner request): each of the two cases closes with an architecture diagram, dark and light, drawn with Archify from a source in `diagrams/`. It shows only what the case text says, under the same rules as R5: no banks, amounts, accounts or private identifiers.

## Out of scope

- Reading the other repositories during the publish run (no network dependency on them).
- A demo of the finance app: production holds real data and stays behind the sign-in gate.

## Assumptions

- Evidence links point to `main`; if a file is renamed there, the owner's next `verify-evidence` run catches it, not the publish.

## Open questions

- None.
