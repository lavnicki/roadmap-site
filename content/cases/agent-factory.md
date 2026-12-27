# Agent Software Factory

*Public repository, with docs in Portuguese.*

## Problem

An AI agent can write a feature in minutes, but it also writes tests that pass without the feature, leaks data into logs and misses race conditions. Reviewing all of it by hand makes me the bottleneck; not reviewing it is worse. I wanted a process where agents do the work and the evidence, not the agent's own word, decides what gets merged.

## Architecture

- **Roles:** a builder works on one task in its own git worktree. A reviewer reads the pull request in a new session, on a different tool or model, and only points out problems. Prompts, checklists and criteria live in the repository, so changing the tool behind a role does not change the process.
- **Gates:** tests, lint and types; contract tests on fictitious data only; an approved review on the exact commit; a limit on pull request size; a deploy with a smoke test before traffic; and a cap on review cycles and usage. If the last cycle is not approved, the task stops and is specified again.
- **Autonomy levels:** at level 0 I review and merge, at level 1 an agent reviews, and at level 2 the merge is delegated: a pull request goes in without me only after a merge check confirms that every gate is green on its latest commit. Moving up is my decision and is recorded.
- **Shared tooling:** a small Python CLI and composite GitHub Actions that each product pins by version.
- **Learning loop:** every review finding is collected into a log. Recurring types become a checklist item or an automatic check.

## How it was built

The factory follows its own process: specs first, then a design with {factory_adrs} ADRs, then tasks, then code. The Personal Finance App, also on this site, is the first product built with it.

## Stack

Python, GitHub Actions, GitHub CLI, Claude Code, Codex, Orca, pytest.

## Results

- **{factory_findings} review findings** logged in the first month, {factory_blockers} of them serious enough to block a merge.
- **{factory_tests} automated tests** for the gates and the CLI.
- **What review did not catch:** platform behavior. A cloud identity setting, a reserved URL path and a browser security policy passed review and only failed on a real deploy. The lesson was to deploy early.
- **Known limit:** the reviewer signs its own report. That is acceptable with one owner, and the history stays auditable on each pull request.
