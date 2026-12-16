# Lab 6 — Forecasting under-five mortality

## Task 6.1 — Plan and review, 2026-12-16

Can a random forest predict next year's national under-five mortality rate more accurately than carrying forward the previous year's rate?

- One row represents one country and target year. Use World Bank `SH.DYN.MORT`, both sexes, deaths before age five per 1,000 live births. A read-only check on 2026-12-16 found 480 distinct country-years with values, 20 countries, 2000–2023. Do not stack estimates from other providers.
- Fit one regressor across countries. Features are this country's rates in the preceding 1–5 calendar years, most recent first. No country ID, target year value, future data, cross-country shifts, interpolation or imputation. Skip incomplete training/test rows. Require all recent lags for the requested forecast. Keep flagged observations.
- Hold out 2023 for every country. Never shuffle across the time boundary. Fit through 2022 and compare predictions with actual 2023 rates. The naive prediction equals the 2022 value on precisely the same rows. Only after scoring, refit on all complete rows through 2023 and predict 2024 for the selected country. This is the next year in the dataset, not a current estimate.
- Primary metric: mean absolute error (MAE) in deaths per 1,000 live births. Also report RMSE, R², counts and the signed MAE improvement (naive minus forest). A positive difference favours the forest. Report its size and how many countries improved. One year cannot establish a lasting advantage.
- Fixed comparisons: naive, then four forests with seed 42 and 300 trees. Reference forest: three lags, unlimited depth, five rows per leaf. Against this reference change one setting at a time: one lag, depth four, or one row per leaf. Record all results, including losses. The lowest observed MAE is descriptive because these same test rows rank the settings.
- Explain the final forest's 2024 Romania prediction with SHAP. Check that the base plus signed contributions equals the forecast. Distinguish model reliance from causal effects.

### Pre-code check

Reviewed against Tasks 6.1–6.6 and the pilot data before implementation. With three lags the first target is 2003, so 2003–2022 supplies 400 training rows and 2023 supplies 20 test rows. The final fit has 420 rows. With one lag the training size changes but the same 20 test countries remain. The test target can enter the final refit only after scoring. An absent year must leave a gap. Test this boundary using recorded inputs and test the paired baseline, HTTP errors and SHAP additivity. Existing checks passed (218 Python, 29 JavaScript, Ruff).

## Tasks 6.2–6.3 — Paired evaluation on real data

On 2026-12-16 the API evaluated every setting on the same 20 countries in 2023. No country was excluded. The naive method reads the most recent lag directly. Each forest averages the predictions of 300 trees. A smaller depth limits the number of splits. A larger minimum leaf size averages more observations at each terminal node. The four settings below vary one choice at a time from the reference.

| Model | Lags | Depth | Min leaf | Train rows | MAE | RMSE | R² | Lower absolute error than naive | Romania 2024 |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|
| Last value | 3 available, uses 1 | — | — | 400 available | 0.3150 | 0.5005 | 0.999611 | — | 6.9000 |
| Reference forest | 3 | Unlimited | 5 | 400 | 0.4520 | 0.7387 | 0.999153 | 4/20 | 6.7484 |
| One lag | 1 | Unlimited | 5 | 440 | 0.3591 | 0.6932 | 0.999254 | 6/20 | 6.7884 |
| Shallow trees | 3 | 4 | 5 | 400 | 0.6947 | 0.9181 | 0.998691 | 5/20 | 6.7532 |
| Smaller leaves | 3 | Unlimited | 1 | 400 | 0.3229 | 0.5103 | 0.999596 | 6/20 | 6.7417 |

**The last value wins on MAE and RMSE.** The lowest forest MAE exceeds the baseline by 0.0079 deaths per 1,000 live births (about 2.5%). Smaller leaves helped relative to the reference, while limiting depth to four made errors larger. Using one lag also admitted 40 earlier training rows, so its improvement cannot be attributed solely to the shorter history.

MAE averages absolute errors. RMSE gives larger misses more weight. R² compares residual variation with the spread of actual country rates. Between-country differences dwarf many year-to-year changes, so even the last value has R² above 0.999. The 2024 column is a separate, unscored forecast. A single held-out year offers limited evidence about other years, particularly after comparing several settings on it.

![Romania forecast and 2023 errors for the best forest](img/lab6-forecast.jpg)

## Task 6.4 — Why did the best forest forecast 6.7417 for Romania?

After refitting through 2023, the forest's SHAP base was 22.211148. Romania's recent values were low relative to the model's training distribution. Each pushed this prediction down. The local values below reconstruct the result to rounding precision.

| Input | Observed | Local contribution | Mean absolute SHAP across 100 training examples |
|---|---:|---:|---:|
| 2023 (lag 1) | 6.9 | −8.393673 | 13.229026 |
| 2022 (lag 2) | 6.6 | −4.654694 | 6.384881 |
| 2021 (lag 3) | 6.4 | −2.421113 | 3.000336 |

The most recent year had the largest contribution both locally in magnitude and across the fixed sample. The comparison starts at the model's base, so the negative contributions are compatible with Romania's rate rising from 6.4 to 6.9. The predicted change from the last observation is only about −0.1583. Adjacent years are correlated. The attribution explains reliance on past rates and gives no evidence that a specific intervention caused the forecast.

![Overall SHAP importance, Romania waterfall and signed effects](img/lab6-shap.jpg)

## Task 6.5 — Coverage and continuous integration

Both local measurements used the same application and ETL code, branch tracking, PostgreSQL and the two opt-in Lab 2 tests. The baseline was taken after adding the forecast and SHAP tests, before the additional coverage tests.

| Local measurement | Python tests | Statements covered | Branch outcomes covered | Combined |
|---|---:|---:|---:|---:|
| Before | 250 | 1,594 / 1,973 | 290 / 414 | 78.93% |
| After | 264 | 1,849 / 1,973 | 338 / 414 | 91.62% |

Nine modules tied at zero. Of them, `etl/verify_sources.py` had the most uncovered statements and branches (77). Offline tests now exercise metadata, non-null versus common-year coverage, invalid countries and incomplete reports. That module reached 93.51%. Cache refresh and import orchestration reached 100%. Tests also check pagination, malformed responses, snapshot integrity, insert/update behaviour, an invalid refresh, command failure reporting and repeatable schema creation. All database writes in tests use temporary schemas. The remaining weakest module is the extraction entry point (`etl/extract.py`, 21.15%). These measurements describe execution, not correctness of every path.

The [workflow](../.github/workflows/tests.yml) runs on pushes to main and pull requests with a disposable PostgreSQL 16 service. The [coverage configuration](../.coveragerc) uses the handout's 85% example as the working floor. Instructor agreement is pending. The [first Ubuntu run](https://github.com/AndreiBujor18/childhealth-explorer/actions/runs/49821409689) passed with 264 Python tests, 34 JavaScript tests and 91.62% coverage. See [GitHub Actions](https://github.com/AndreiBujor18/childhealth-explorer/actions/workflows/tests.yml) for the status of each commit.

## Verification and reproduction

Run the [README checks](../README.md#tests), then start the application with the imported pilot and run `python -m scripts.check_lab6`. The [live check](../scripts/check_lab6.py) calls eight pages and metadata routes, evaluates five configurations, validates three error cases and recomputes MAE, RMSE and R² from country predictions. The [saved responses](evidence/lab6-forecasts.json) include requests, predictions and explanations without the Plotly payloads. Nothing is imported.

The local suite passed with 264 Python tests and 34 JavaScript tests. Ruff and the dependency check passed. A Chrome check exercised the naive forecast, the smaller-leaf forest with SHAP, a country change, removal of stale explanations, a narrow viewport and a Lab 5 KNN evaluation. The [model card](model_cards/forecast.md) describes appropriate uses and limitations.

### Follow-up review, 2026-12-16

The review reconstructed the mortality features independently with PostgreSQL window functions on the complete panel and fitted the four forests separately. All 100 country predictions across the five evaluations matched, as did their metrics and Romania's next-year values. Repeating the live check reproduced the saved evidence, including SHAP effects. The database still held 4,309 observations, 335 flags and 36 import logs, with zero duplicate natural keys.

The live API also handled all nine indicators with one through five lags (45 SHAP checks with ten trees), all 20 countries with the naive mortality rule and ten malformed or unsupported requests after the correction. The earlier HTTP suites passed 19 Lab 4 and 28 Lab 5 checks.

- A NUL character in an indicator code previously reached PostgreSQL and returned HTTP 500. The forecast request now rejects it with JSON 422. A regression test checks that no lookup occurs.
- At 320 px the score table forced the chart and page to overflow. The page now fits at 320, 390, 768 and 1280 px. The [optional layout check](../scripts/check_forecast_layout.cjs) runs with `node scripts/check_forecast_layout.cjs` when Chrome, the Playwright Node module and the local pilot are available. Additional Chrome checks confirmed that a cancelled request cannot replace the new country and that scores remain visible when Plotly is unavailable.

After both corrections, **265 Python tests and 34 JavaScript tests passed locally** with 91.62% combined coverage. The separate browser check is outside the Node unit test count.

### Reading the forecast code

Start with `ForecastService.evaluate` in the [forecast service](../app/services/forecast_service.py). With three previous years, the 2023 example pairs the 2023 observation with `previous_values` from 2022, 2021 and 2020, in that order. The first value also supplies the naive prediction.

1. `_split_by_year` puts 2023 in the test set. `evaluation_model` learns from 400 earlier country-years. Both methods are scored on the same 20 countries.
2. `final_model` learns from all 420 examples after scoring. It uses 2023, 2022 and 2021 to predict 2024 for the selected country.
3. The [API controller](../app/controllers/api/forecast_api.py) adds the trend and any requested [SHAP charts](../app/controllers/api/figures.py). The [forecast view](../app/static/js/forecast-view.js) displays scores, country predictions and explanations separately.

The readability review on 2026-12-16 compared 15 JSON responses before and after the changes. The API schema, model options, relationship analysis, six classification runs and five forecast runs matched, including chart data. The five saved forecast reports also reproduced exactly. All 265 Python and 34 JavaScript tests passed locally. Combined coverage was 91.99% (1,953 of 2,079 statements and 366 of 442 branches).
