# Expected values for tests/fixtures/valid.json

- **Expected values** (with `start_year=2026`, `today=2027-02-01`, `chart_min_weeks=4`):
    - Dates: rows 28/12–30/12 → 2026; 05/01 onward → 2027.
    - Reconciliation: Σ Feito = 15.0; Σ Não feito = 1.0; Σ all = 22.0 → matches the totals.
    - alpha: done 6.5, planned 9.5, In progress, modules `alpha-m1` Done and `alpha-m2` Planned. beta: done 6.5, planned 8.5, In progress. delta: done 10.0, planned 10.0, Done (manual), credential_url filled. gamma, Interno X and the Missed row: absent.
    - data-platforms (experience, ADR-22): done 23.0, planned 28.0, pct null (82.1 if it were learning), In progress, courses `[alpha, beta, delta]`, projects `[public-proj]`. llm-engineering (learning): planned 0 but with a public project → status In progress, pct null, courses `[]`, projects `[private-proj]`. secret-comp and hidden-proj: absent.
    - KPIs: hours_done 23.0; hours_planned_total 28.0; pct_plan 82.1; courses_done 1; courses_total 3; study_start 2026-12-28.
    - weekly (only Cronograma hours, no manual): `2026-12-28 → 5.0`; `2027-01-04 → 9.0`; `2027-01-11 → 10.5`; `2027-01-18 → 13.0` (4 weeks ≥ 4, so the chart appears).
