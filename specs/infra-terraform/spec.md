# infra-terraform — Spec

> Status: Phase 2, 2026-11-28. Extends `specs/roadmap-site` (R1–R9, ADR-01..12). ADRs for this feature start at ADR-13 (see `design.md`).

## Problem

The site reads the private Google Sheet with a long-lived service-account JSON key stored in the `GOOGLE_SA_JSON` GitHub secret. Everything on the Google Cloud side (the project's enabled APIs, the read-only service account, the key) was created by hand, following the README. As a result:

- A leaked key keeps working until someone notices and revokes it. The repository is public, so its workflows are an attack surface.
- The setup cannot be reviewed, reproduced or rolled back. Changes to it leave no history.
- A personal goal: the owner wants real experience with platform practices (Terraform with remote state, keyless CI-to-cloud auth, a plan/apply pipeline), and this repository is the place where that experience is real rather than a tutorial.

## Goal and success metric

Goal: no long-lived Google credential exists anywhere. The Google Cloud side of the site is code, and every change to it goes through a pull request that shows a plan and is applied only after approval.

Success metric (all of them):

1. `publish` and `audit` succeed for 3 consecutive days using keyless auth.
2. The service account has **zero** user-managed keys, and the `GOOGLE_SA_JSON` secret no longer exists.
3. A PR that changes `infra/` gets a plan summary comment; merging it runs `apply` only after the owner approves the `infra` environment.
4. `terraform plan` on `main` reports no changes (no drift) after the cutover.
5. No GCP identifier (project id, project number, service-account email, provider resource name) appears in the repository, the published site, PR comments or job logs: `roadmap audit-repo` and `roadmap audit-live` stay green.

Effort budget: 6–10 hours. This is not a new study track.

## Out of scope

- Creating the GCP project, enabling billing and the budget alert (manual, one time).
- Sharing the sheet with the service account (it stays shared; the email does not change).
- GitHub-side settings as code: secrets, the `infra` and `github-pages` environments, Pages and branch protection stay manual.
- Multiple environments (dev/prod), Terraform modules, Terraform Cloud.
- Any change to what the site shows, except the "How this site works" pipeline (R6).

## Personas and stakeholders

- **Owner** (only maintainer): reviews plans, approves applies, runs the one-time bootstrap.
- **Site visitor / recruiter**: sees "How this site works" and the public repository (README, ADRs, workflows).
- **Attacker** (threat model): can read everything public (code, logs, PR comments) and can open PRs from forks.

## Functional requirements

### R1 — Google Cloud side as code
As the owner, I want the APIs, service accounts, identity federation and state bucket described in Terraform, so that the setup is reviewable and reproducible.
- **Given** the manually created read-only service account and the already enabled Sheets API, **when** the first apply runs, **then** they are imported, not recreated: the service account email does not change and the sheet keeps working.
- **Given** `main` after the cutover, **when** `terraform plan` runs, **then** it reports no changes.

### R2 — Remote state with a documented bootstrap
As the owner, I want the state in a private, versioned bucket with locking, so that CI and my machine share one state safely.
- **Given** an empty project, **when** I follow the bootstrap runbook, **then** the first apply runs locally with local state and the state is then migrated to the bucket that this same apply created.
- **Given** a destroy plan that includes the state bucket, **when** apply runs, **then** Terraform refuses.

### R3 — Keyless auth for the site pipeline
As the owner, I want `publish` and `audit` to read the sheet through short-lived tokens obtained with GitHub OIDC, so that no key can leak.
- **Given** a scheduled or manual run on `main` of this repository, **when** the job authenticates, **then** it impersonates the read-only service account and reads the sheet.
- **Given** a run from any other repository, fork or branch, **when** it tries to authenticate as the read-only service account, **then** Google refuses.
- **Given** the owner's machine, **when** the owner runs the build against the real sheet, **then** it works through Application Default Credentials with impersonation, without a key file.

### R4 — Plan on PR, apply on merge with approval
As the owner, I want every infra change to show a plan on its PR and to be applied only after I approve it, so that nothing reaches the cloud unreviewed.
- **Given** a PR from a branch of this repository that changes `infra/`, **when** CI runs, **then** the static checks (fmt, validate) pass and a single PR comment shows the plan summary (counts and resource addresses), updated on each push.
- **Given** a PR from a fork, **when** CI runs, **then** only the static checks run, without cloud credentials.
- **Given** a merge to `main` that changes `infra/`, **when** CI runs, **then** apply waits for approval of the `infra` environment and only then runs.
- **Given** the plan identity, **when** it tries to change anything, **then** Google refuses (read-only, except for the state lock).

### R5 — Nothing identifying leaks
As the owner, I want GCP identifiers kept out of public surfaces, consistently with ADR-09.
- **Given** any file in the repository, **then** it holds no project id, project number or service-account email: they come from secrets or a git-ignored `terraform.tfvars`.
- **Given** a plan or apply in CI, **then** the log and the PR comment show only counts and resource addresses, never attribute values.
- **Given** a rendered page that contains the project id, project number, a service-account email or a workload identity provider name, **when** the build scans it, **then** the deploy is blocked (runtime literals from secrets, plus a pattern for provider resource names).

### R6 — Visible on the site and in the docs
As a visitor, I want "How this site works" and the README to show that the infrastructure is code and the pipeline is keyless.
- **Given** the home page, **then** the pipeline shows a `provision` step (Terraform, keyless OIDC) and the README describes the bootstrap and the new secrets instead of the JSON key.

## Non-functional requirements

- **Security:** least privilege per identity (read-only SA with no project roles; plan SA read-only; apply SA scoped to what this root manages). The federation trusts only this repository, pinned by numeric repository and owner ids.
- **Cost:** about zero. One regional bucket in a free-tier region, a few KB of state, free GitHub Actions minutes for a public repository. A US$1 budget alert (manual).
- **Reliability:** the switch must not break the daily publish for more than one run. Rollback means creating a new key and restoring the secret (documented).
- **Maintainability:** Terraform and provider versions pinned; `.terraform.lock.hcl` committed; one root (`infra/`), no modules.
- **Language:** artifacts, ADRs and comments in English.

## Assumptions

- The owner enables billing on the existing project before the bootstrap.
- The owner can approve their own deployments in the `infra` environment (single maintainer; "prevent self-review" stays off).
- The owner's Google account has Owner on the project for the one-time local bootstrap.

## Open questions

- Exact roles for the plan SA (`roles/viewer` + `roles/iam.securityReviewer` expected). Adjust in T3 if the first plan fails for permissions. Owner: main session.
- Whether the Archify SVG re-export is a manual step (it was in T25). Owner: owner.
