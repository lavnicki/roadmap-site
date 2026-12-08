# job-triage-agent — Design

> Spec: `specs/job-triage-agent/spec.md`. ADR-41.

## Components

| File | Change |
|---|---|
| Sheet `Publico` (owner) | Project row id, titles, descriptions and stack; `pai` of the agent's infra rows; the intro-direction texts. |
| `content/cases/job-triage-agent.md`, `.pt.md` | Renamed from `job-search-agent*`; copy per R3/R4. |
| `diagrams/job-triage-agent.architecture.json`, `static/diagrams/job-triage-agent*.svg` | Renamed; apply step, career form and company filter removed (R5). SVGs edited in place, matching the JSON. |
| `config/site.yaml` | `project_metrics` key renamed; new `redirects` map. |
| `data/evidence.json` | Snapshot key renamed (hashes depend on row id and path only, so they stay valid). |
| `src/roadmap/config.py` | `redirects: dict[str, str]`, both sides site-relative `.html` paths. |
| `src/roadmap/render.py`, `templates/redirect.html` | Writes one redirect page per entry, unless the path was already generated. |
| `static/lang.js` | `<html data-redirect>`: `location.replace(target + search + hash)` before anything else. |
| `tests/` | Redirect page, config validation, forbidden copy in the rendered agent pages. |

## ADRs

### ADR-41: Old URLs redirect through lang.js

- **Context:** GitHub Pages serves static files only (no HTTP redirects). The CSP allows only `lang.js` as a script, and the leak scan blocks any other script.
- **Options:** (a) delete the old page (published links break); (b) a meta refresh only (loses `?lang=pt` and the `#anchor`); (c) a redirect page whose `<html data-redirect>` is read by `lang.js`, with a meta refresh inside `<noscript>`.
- **Decision:** (c). The query and hash survive, no new script or CSP change is needed, and visitors without JavaScript still get the meta refresh and a link.
- **Consequences:** `lang.js` grows by a few lines (still under its 4 KB budget). Redirect targets are validated in config (site-relative `.html` path) so a sheet or config typo cannot send visitors off-site.
