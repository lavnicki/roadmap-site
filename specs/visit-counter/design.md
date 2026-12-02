# visit-counter — Design

> Spec: `specs/visit-counter/spec.md`

## Overview

```mermaid
flowchart LR
  C[config/site.yaml<br/>goatcounter_code] --> T[templates/base.html<br/>html data-count + CSP img-src]
  T --> P[dist pages]
  J[static/lang.js<br/>reads data-count] --> P
  P -->|new Image&#40;&#41;.src| G[lavnicki.goatcounter.com/count]
  L[leakscan<br/>data-count is a link] --> P
```

## Components

| File | Change |
|---|---|
| `config/site.yaml` | `goatcounter_code: "lavnicki"` |
| `src/roadmap/config.py` | optional `goatcounter_code` (lowercase letters, digits, `-`) and a `count_url` property |
| `templates/base.html` | `data-count="{{ config.count_url }}"` on `<html>` and the counter origin in the CSP `img-src`, both only when set |
| `static/lang.js` | sends the count; handles `#toggle-count`; size budget 4 KB (was 3 KB, ADR-35) |
| `src/roadmap/leakscan.py` | `data-count` joins the attributes checked as links |
| `config/guardrails.yaml` | `lavnicki.goatcounter.com` in `allowed_link_hosts` |
| `tests/` | config, render, lang.js and leak scan tests |
| `README.md` | one line about the counter |

The request, from `lang.js`:

```js
new Image().src = url + "?p=" + enc(location.pathname) + "&r=" + enc(doc.referrer) + "&t=" + enc(root.dataset.titleEn) + "&rnd=" + Math.random();
```

## Security and governance

- No third-party script: the URL lives in the HTML (checked by the leak scan), never in `lang.js` (whose scan still blocks any URL).
- The CSP gains only `https://<code>.goatcounter.com` in `img-src`; `script-src` and `connect-src` (through `default-src 'self'`) do not change.
- GoatCounter sets no cookie and stores no IP address, so no consent banner is needed (spec roadmap-site: "no analytics requiring a consent banner").
- The query string (`?lang=pt`) is not sent: only the path.

## Cost estimate

Zero: GoatCounter's free plan.

## ADRs

### ADR-40: Count visits with a GoatCounter image request sent by `lang.js`

- **Context**: the owner wants to know if the site is visited; ADR-19 allows only `lang.js` as a script, with a strict CSP.
- **Options**: (a) GoatCounter's `count.js` from `gc.zgo.at`; (b) a static `<img>` pixel in the template; (c) `lang.js` builds the same pixel request with the referrer; (d) GitHub repository traffic only.
- **Decision**: (c). The counter URL comes from `config/site.yaml` into a `data-count` attribute; `lang.js` sends one image request per page view. `#toggle-count` saves `skipcount` in `localStorage` to stop counting the owner's browser.
- **Consequences**: keeps ADR-19 (one first-party script) and adds only an `img-src` origin to the CSP. A static pixel (b) would lose the referrer (the browser sends the page itself as `Referer`) and would count crawlers; (a) would add a third-party script; (d) does not see the site. Visitors without JavaScript are not counted.

## Risks

- A wrong code sends counts nowhere → the owner checks the dashboard after the first publish (T4).
- The leak suite count quoted on the site does not change: the new checks are pytest tests, not eval cases.
