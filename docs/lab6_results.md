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
