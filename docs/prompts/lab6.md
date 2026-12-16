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
- **Lab 6: record the independent forecast review and regression checks** — Recorded the repeated numeric comparison, real API errors and Chrome results. The extra API regression brings the Python total to 265. The published forecast values remain unchanged.

## Prompt 4 — readability and variable names

> Profa mi-a zis că vrea să avem un cod pe care să îl putem citi mai ușor, adică un cod mai citibil (și mi-a menționat de numele variabilelor)

Codex desktop, GPT-6.3 Astra, 2026-12-16. The student relayed the instructor’s request for readable code and descriptive variable names. Preserve the published API, experiment settings and numerical results.

- **Lab 6: name forecast examples and separate evaluation from the final fit** — Replaced positional pairs with named observations and previous values. Made the year split, paired scoring, final fit and SHAP calculation explicit. Updated the recording test to describe the two fits and the calendar gap.
- **Lab 6: make metric formulas and model parameter checks readable** — Named the four confusion counts and each metric in the result. Split individual parameter checks from default handling and clarified the previous-year column, depth setting and random seed. Kept the standard scikit-learn method signatures.
- **Lab 6: separate forecast scores, country predictions and SHAP display** — Named the selected model, pending request, prediction and effect. Gave each result table a separate method and made the tests show which request is cancelled and which one finishes.
- **Lab 6: clarify shared table and parameter controls** — Separated row headings from numeric cells and choice fields from numeric inputs. The classification form now names the holdout condition and reads each setting on its own line.
- **Lab 6: name country observations and available years in the analysis repository** — Made the provider lookup and SQL filters easier to follow. Named the average and the count of available years in the query and mapped the result to explicit country fields. Replaced abbreviated session and row names in the integration tests.
- **Lab 6: separate global SHAP importance from country contributions** — Named the observed values, input years and signed contributions in the chart code. Split the two SHAP charts into functions and made the API tests identify the missing year and the waterfall trace.
- **Lab 6: explain the training years and independent score checks in code** — Replaced the unexplained 23 with the start year, held-out year and lag count. Separated score calculations, paired predictions, SHAP totals and invalid requests. The live script reproduced all five saved reports in a temporary directory.
- **Lab 6: name the mortality periods and training countries in classification** — Named the initial and final mortality values and counted partial inputs separately from missing years. Made the holdout indices and fold preprocessing explicit. Each entry point validates its query once, and the report uses named fields.
- **Lab 6: distinguish predictors, outcomes and controls in regression** — Named the regression inputs and fitted values for each model, and moved the design matrix into the fitting function. Kept x and y as the public chart coordinates. Named the fields on country points and the analysis report.
- **Lab 6: match the MAE improvement formula to the experiment plan** — Use baseline MAE minus model MAE in the display logic so a positive value reads as improvement throughout. The previous direction and messages were equivalent. Checked both signs for differences smaller than the display precision.
- **Lab 6: document the forecast code path and readability checks** — Added a short reading guide with the three input years and two model fits. Verified 265 Python and 34 JavaScript tests, 91.99% combined coverage, Ruff, dependency consistency, 15 unchanged JSON responses, five reproduced reports, 28 Lab 5 HTTP checks and both pages in Chrome.

## Prompt 5 — consolidate the readability work

> Văd că ai făcut commit-uri noi pentru unde ai reformulat

> Nu era nevoie de commit-uri noi. Poți modifica să ștergi aceste noi commituri și doar să le modifici pe cele anterioare?

Codex desktop, 2026-12-16. The eleven titles in Prompt 4 describe the original review steps. Their changes were folded into the existing Lab 6 commits at the student's request. The final tracked files were identical before and after consolidation. Three intermediate versions were tested and GitHub Actions passed on the revised history.

## Prompt 6 — project description and test demonstration

```text
Am mai prins astea 2, poate te ajută cu ceva. - data viitoare vrea să vdă testele de interfata, algoritmi, cum am testat algoritmii. \
\- descrierea să fie într-un folder docs (descrierea proiectului, ce vrem noi să facem)- data viitoare vrea să vdă testele de interfata, algoritmi, cum am testat algoritmii. \
\- descrierea să fie într-un folder docs (descrierea proiectului, ce vrem noi să facem)
```

The student chose the following Git option.

> Un singur commit nou pentru cerințele profesoarei

Codex desktop, GPT-6 family, 2026-12-16. The student relayed the instructor's two priorities and chose one commit. Codex prepared the material and ran the checks.

- **Lab 6: describe the project and demonstrate interface and model tests** — Added the [project description](../README.md) and [demonstration guide](../testing.md). Four small Python examples check the majority rule, a change in the KNN vote, a linear SVM boundary and the average of ten tree predictions. Four Playwright tests exercise real forms, validation, forecasts, SHAP and classification history on the local pilot. No application logic or source data changed.
- Local verification passed with 269 Python tests, 34 JavaScript module tests and 91.99% combined Python coverage. Ruff and the dependency check passed. The same four Chrome tests passed both headlessly and in the visible demonstration. The separate layout check passed at all four widths. The Chrome checks require the imported pilot and run outside the CI suite.
