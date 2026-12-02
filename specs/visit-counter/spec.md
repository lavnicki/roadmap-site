# visit-counter — Spec

> Status: approved, 2026-12-02 (owner asked for GoatCounter, account code `lavnicki`). ADR-40 (see `design.md`).

## Problem

The owner cannot tell whether anyone opens the site. GitHub Pages has no visit statistics, and the repository traffic page only counts visits to the repository on github.com (on 2026-12-01: one unique visitor, the owner).

## Goal and success metric

Goal: count page views of the site, with the referrer, without cookies, consent banners or a third-party script.

Success metric (all of them):

1. A visit to the home or the case page shows up in the GoatCounter dashboard (`https://lavnicki.goatcounter.com`) with its path and, when the browser sends one, its referrer.
2. `lang.js` is still the only script the site loads; the CSP still allows scripts only from the site itself.
3. The owner can stop counting their own visits from a browser by opening the site with `#toggle-count`.
4. `pytest`, `roadmap eval-leaks`, the publish and the audit stay green.

## Requirements

- **R1 Count each page view**: Given the counter code is set in `config/site.yaml`, when a page loads with JavaScript, then the browser sends one image request to `https://<code>.goatcounter.com/count` with the path, the referrer and the English page title.
- **R2 No new script, narrow CSP**: Given the counter is on, then the page loads no script other than `lang.js`, and the CSP changes only by adding the counter origin to `img-src`.
- **R3 Off when not configured**: Given no counter code, then the page has no counter attribute and the CSP is the one of ADR-19.
- **R4 Owner opt-out**: Given a browser that opened the site with `#toggle-count`, then later visits from that browser are not counted until it opens `#toggle-count` again. Automated browsers (`navigator.webdriver`) are never counted.
- **R5 Only the allowed host**: Given the counter URL in a page, then the leak scan checks its host against `allowed_link_hosts`, like any link.

## Out of scope

- Visits without JavaScript (no `<noscript>` pixel: few visitors, and it would also count bots).
- Events (clicks on buttons), screen size and the language chosen.
- Showing the count on the site.

## Personas and stakeholders

- Visitor / recruiter: reads the site; sends no cookie and no personal data.
- Owner (Lucas): reads the dashboard; owns the GoatCounter account.

## Assumptions

- GoatCounter's free plan stays available for personal, non-commercial sites.
- GitHub Pages sends `strict-origin-when-cross-origin`, so referrers from other sites arrive as an origin only.

## Open questions

- None.
