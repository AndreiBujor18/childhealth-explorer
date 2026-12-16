# Lab 6 — AI assistance record

Codex desktop, GPT-6.3 Astra, 2026-12-16. Commit titles identify the changes in Git. Prompts are reproduced in the original language. Implementation and review are AI-assisted. No manual student code changes are claimed.

## Prompt 1 — review the two attached lab specifications

> Nice. Uite noul laborator. Analizează-l cu atenție

Read-only review of the two PDFs and the project. Proposed a forecast of under-five mortality instead of importing the example life expectancy series. No code change.

## Prompt 2 — implement the proposed lab

> Nice. Bun, să-i dăm bice. Succes

Results, decisions and corrections by commit follow. The scope is Tasks 6.1–6.6. The optional extensions are separate from the required forecast.

- **Lab 6: define the chronological forecast and comparison plan** — Task 6.1 and this record. Chose a single World Bank mortality series to avoid counting the same estimates across providers. Fixed the comparisons before fitting.
- **Lab 6: read annual country series for a single provider** — Added YearValue, the reader contract, the DAL query and PostgreSQL tests. Retained flagged rows and excluded nulls and sex-specific observations.
- **Lab 6: add last-value and forest regressors with paired error metrics** — Shared parameter validation with classifiers. Tested the previous-year rule, forest limits, known errors and undefined R² for constant or single targets.
- **Lab 6: separate the held-out year from the final forecast fit** — Built calendar lags and paired predictions. A recording test inspects every training target and feature vector, including a gap and reversed input. Refit only after scoring.
- **Lab 6: expose forecast settings, paired scores and the country chart via REST** — Wired an injected service, typed responses and Plotly chart. Checked successful responses, gaps, metadata, 404 and 422 including oversized numbers.
- **Lab 6: share parameter controls and compare forecast errors in the browser** — Reused classification form helpers and JSON transport. Tested ranges, error direction, undefined metrics and cancellation signals.
- **Lab 6: show annual forecasts and paired country results on the Forecast page** — Added the page shell, navigation, controller, view and page tests. Reused the Plotly page router. An outdated response cannot replace a newer result.
- **Lab 6: explain the final forest using signed SHAP contributions** — Added SHAP, bounded deterministic sampling and regressor capabilities. Tested additivity, a synthetic first-order process and rejection for the naive forecast. Feature rankings on real data remain empirical. The existing API test caught a 400 because the echoed settings rejected the new explain field. Added the matching request and result types in this commit.
- **Lab 6: expose SHAP availability and plot global and local contributions** — Added optional Plotly outputs. Tested waterfall years and total, importance values, invalid requests and the default response without SHAP.
- **Lab 6: show global importance and the country waterfall on demand** — Displayed both charts and a table with precise input years, local effects and mean magnitudes. Tested clearing the explanation on a switch back to naive.
- **Lab 6: independently check the five forecast runs on the pilot** — Added the live check and its JSON evidence. Recomputed all three scores, checked paired IDs and actuals, SHAP additivity, charts, pages and error responses. Kept all four forests despite higher MAE than naive.
- **Lab 6: measure branch coverage and test source reports, snapshots and imports** — Measured 78.93% before the new tests and 91.33% after them. Covered offline cache refresh, pagination, missing observations, CLI reports and imports into a rolled-back schema. Corrected the synthetic seed sequences and a test bracket before committing. Used the example 85% floor pending instructor agreement.
- **Lab 6: run Python, PostgreSQL and JavaScript checks on pushes and pull requests** — Added a read-only Actions workflow with a disposable PostgreSQL service, both database URLs and the Lab 2 integration switch. Tested initialising an empty schema twice, covering the remaining previously unexecuted bootstrap module.
- **Lab 6: document forecast results, SHAP interpretation, coverage and architecture** — Updated the README and architecture, wrote the model card and results, and saved real browser screenshots. Verified the numbers against the JSON and the first green Actions run. Recorded 91.62% final local and CI coverage after the bootstrap test.

## Prompt 3 — repeat verification

> Gata, așa rapid? Wow, astra 6.3 chiar că este rapid. Mai verifică o dată totul

Codex desktop, GPT-6.3 Astra, 2026-12-16. Reviewed Tasks 6.1–6.6, reran the suites and reconstructed the five experiments independently with SQL window functions and a separate fit. All 100 country predictions matched. Additional checks included invalid requests and narrow screens.

- **Lab 6: reject NUL in forecast indicator codes before PostgreSQL returns a server error** — Reproduced HTTP 500 for an indicator code containing a NUL byte. The regression test showed it reached the repository. Validate the text in the forecast request so invalid codes return a field-specific JSON 422.
- **Lab 6: keep the forecast chart and score table within narrow screens** — Reproduced 327 px of page width at a 320 px viewport. Allowed grid children to shrink and metric headings to wrap. Added a live Chrome regression check at four widths with SHAP, the expanded country table and a return to the naive model.
