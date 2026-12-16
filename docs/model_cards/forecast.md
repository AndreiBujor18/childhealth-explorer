# Model card — One-year under-five mortality forecast

## Decision and intended use

For this pilot, carry the previous year's rate forward. That rule achieved the lowest 2023 mean absolute error. The random forest provides an educational comparison and an example of how to explain a fitted prediction. Use the page for teaching and exploration of national aggregates. It has no validation for individual risk, clinical decisions, resource allocation or official projections.

## Data and target

The target is World Bank `SH.DYN.MORT`, deaths before age five per 1,000 live births, both sexes. The pilot contains 480 values from 20 selected countries, 2000–2023. There were no missing country-years in this series. We kept flagged values and used only this provider to avoid repeating mortality estimates. The page also supports other series. Results here apply only to this target and snapshot.

## Model and evaluation

One pooled scikit-learn random forest regressor predicts a country's numerical rate from its own preceding calendar years. Trees split rows by lag thresholds and average the training targets within each leaf. Averaging the trees' estimates reduces variation between individual trees. Seed 42 and 300 trees were fixed. A missing required year removes that example.

The best forest used three lags, unlimited depth and a minimum of one row per leaf. Training covered 400 country-years with targets in 2003–2022. Both models predicted the same 20 countries in 2023. No 2023 outcomes entered this fit. Errors are equally weighted by country.

| 2023 test | MAE | RMSE | R² | Romania 2024 after refit |
|---|---:|---:|---:|---:|
| Last value | 0.3150 | 0.5005 | 0.999611 | 6.9000 |
| Best of four forests | 0.3229 | 0.5103 | 0.999596 | 6.7417 |

The forest reduced absolute error for six countries. The overall MAE increased by 0.0079. For the unscored 2024 forecast the forest was refitted on 420 complete rows through 2023. Its largest local SHAP contribution for Romania was the 2023 rate (−8.3937 relative to the model base, with other contributions also included). See the [full comparison and explanation](../lab6_results.md) and [paired predictions](../evidence/lab6-forecasts.json).

## Limitations

- One test year, the same countries over time and four settings ranked on that year make the best forest score an exploratory comparison. Performance in another year or country may differ.
- Large differences in country levels can produce very high R² even when carrying the last value forward works better. The sample is small and unrepresentative. The average gives small and large countries equal weight.
- Input estimates may be revised. Historical series reflect the downloaded data version. This retrospective exercise does not reconstruct the data available to a forecaster in 2022.
- Trees average observed training targets and cannot extrapolate outside their range. Lagged rates alone cannot anticipate an unprecedented shock. The experiment covers one step and provides no prediction intervals.
- Adjacent lags are correlated. SHAP attributes the fitted output to inputs. These contributions do not identify the effects of vaccines, spending or interventions.
