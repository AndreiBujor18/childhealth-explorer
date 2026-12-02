# Lab 5 — Analysis and classification

## Plan checked before implementation (2026-12-02)

The student approved the two-analysis proposal and the lecturer's incremental workflow before implementation. The plan was independently checked against Tasks 5.1–5.5 and the existing indicator catalogue. A read-only database check confirmed the period coverage before fitting any models. The following threshold is fixed before model evaluation, not selected to maximise accuracy.

### Statistical analysis

- Question: is higher measles vaccination coverage associated with lower under-five mortality, including after adjustment for GDP per capita?
- Indicators: UNICEF `IM_MCV1` (percent), World Bank `SH.DYN.MORT` (deaths per 1,000 live births), and World Bank `NY.GDP.PCAP.PP.KD` (constant 2021 international dollars, PPP).
- Unit and period: one row per country, means of available BTSX yearly observations during 2015–2019. The 20-country pilot is not a representative global sample. Missing years and excluded countries must be reported.
- Method: Pearson and Spearman correlations, simple OLS and OLS adjusted for log10 GDP. Use the same complete-case sample for both regressions. Report slope, 95% confidence interval, p-value and R². Provide a scatter plot, fitted line and exact country table.
- Meaning: the slope describes a country-level association per unit of the explanatory indicator; an adjusted slope accounts for the specified GDP covariate only. Neither association nor R² establishes causation. Model assumptions and the small sample limit inference.

### Machine learning analysis

- Question: do early vaccination and socioeconomic indicators help classify countries whose under-five mortality subsequently fell by at least 50%?
- Unit: one country per sample, at most 20 samples, not 4,309 independent observations.
- Features: 2000–2004 means of `IM_MCV1`, log10 `NY.GDP.PCAP.PP.KD`, and `SH.XPD.CHEX.GD.ZS` (health expenditure as percent of GDP).
- Target: class 1 when `(mortality_start - mortality_end) / mortality_start >= 0.50`, using World Bank `SH.DYN.MORT` means for 2000–2004 and 2015–2019. Otherwise class 0. This is an educational definition, not a clinical or official SDG threshold.
- Feasibility check: all 20 countries have five available years per default feature and target period; 5 are positive and 15 negative at the fixed 50% threshold.
- Leakage prevention: features use the early period only. No alternative contemporaneous mortality estimate is a feature. Imputation and optional scaling are fitted inside each training fold. Missing targets and samples with no usable features are excluded explicitly.
- Models: majority-class Dummy baseline, K-nearest neighbours and support vector machine. Describe parameter names, ranges and help once, and use that metadata for validation and browser inputs.
- Validation: reproducible stratified holdout and leave-one-out. Check class counts and the smallest training fold before fitting. Compare only evaluations with identical data and split settings when attributing a difference to an algorithm parameter.
- Outputs: fixed 2×2 confusion matrix; sensitivity, specificity, precision, negative predictive value and accuracy; evaluated-country predictions and errors; class/sample counts and exclusions. Undefined metrics appear as an em dash.
- Demonstration: baseline, KNN k=1, KNN k=5 and SVM under the same validation/data settings. The two KNN runs isolate one parameter change. Better-than-baseline performance is tested on learnable synthetic data, not promised for this small real dataset.

## Construction and delivery

Only DAL queries PostgreSQL. Services return plain domain values. REST controllers map request/response models and errors. Python Plotly builds figures (including axes and labels) in the presentation layer; the client renders those figure objects. Frontend forms, results and comparison are introduced separately. Each functionality carries its meaningful tests in its own reviewed commit, with AI prompt provenance.

Lab 4 sent period averages to JavaScript, which built a Chart.js configuration. Lab 5 sends Python-built Plotly figures as JSON. Plotly.js still renders them in the browser. The browser-only run comparison is constructed locally because its run history lives in browser memory; reloading clears that history.

Nested validation, database persistence of experiments and a third analysis are optional and outside this implementation. No separate PDF is required. Screenshots, actual results and limitations are added below after verification.

## Verified statistical results

The live check on 2026-12-02 used the planned 2015–2019 period. All 20 countries were included in both regressions. Every country had five available yearly values for each requested indicator; no country was excluded. The saved [HTTP evidence](evidence/lab5-http-checks.json) contains the exact country values, full-precision results and figure metadata, with the latest verification timestamp.

| Correlation | Estimate | p-value |
| --- | ---: | ---: |
| Pearson r | −0.9014 | 5.823 × 10⁻⁸ |
| Spearman ρ | −0.7388 | 0.0001986 |

| Regression of mortality on vaccination | Vaccination slope | 95% confidence interval | Slope p-value | R² |
| --- | ---: | --- | ---: | ---: |
| Simple OLS | −2.4714 | [−3.0593, −1.8835] | 5.823 × 10⁻⁸ | 0.8125 |
| OLS adjusted for log10 GDP | −1.9659 | [−2.3557, −1.5760] | 6.202 × 10⁻⁹ | 0.9391 |

Vaccination coverage is measured in percent. A one-percentage-point difference in coverage is associated with about 2.47 fewer under-five deaths per 1,000 live births in the simple model, or 1.97 fewer after adjustment for GDP. These are fitted differences between countries, not estimated effects of administering a vaccine to an individual. GDP is transformed with log10: one unit represents a tenfold difference in GDP per capita. The adjusted graph holds this transformed control at the sample median so that its line describes a single conditional relationship.

The proposed statistical question is supported as an association within this sample: both correlations are negative, and the vaccination slope remains negative after the specified adjustment. The smaller adjusted slope indicates that the simple association also reflects differences related to GDP. It does not identify a causal vaccination effect. The adjusted model's R² describes fit to these same 20 country means; it is not a cross-validated ML score.

The confidence intervals and p-values depend on the OLS assumptions. The countries form a selected pilot rather than a representative global sample. Mortality figures include modelled source estimates, whose estimation uncertainty is not propagated into these calculations. Country-level aggregation conceals differences within countries. Extreme country values could influence the fitted line; the difference between Pearson and Spearman is a reason to inspect the points, not proof that such influence has been measured. Other potential confounders remain outside the model.

![Statistical relationship, regression summaries and country values](img/lab5-relationship.jpg)

## Verified classification results

The eight evaluations used the fixed 50% reduction threshold, the planned periods and the same 20 eligible countries. There were 15 class-0 countries and 5 class-1 countries. No sample was excluded and no default feature required imputation. Class 1 means a relative mortality reduction of at least 50%; class 0 does not mean that a country has high absolute mortality or poor health care. A country starting with very low mortality may remain in class 0.

Shared settings were seed 42, median imputation inside each training fold, scaling enabled and a 25% holdout fraction. KNN used uniform voting and Euclidean distance. SVM used C=1, the RBF kernel and gamma=scale. The threshold was fixed before evaluating the algorithms and was not changed to improve a score.

All values below are percentages. Precision is PPV; NPV is the negative predictive value. An em dash means an undefined denominator, such as a model that never predicts class 1.

### Leave-one-out: 20 evaluated countries

Each prediction used a model trained on the other 19 countries. The confusion matrix uses actual classes as rows and predicted classes as columns, in the order [0, 1].

| Algorithm | Confusion matrix | Accuracy | Sensitivity | Specificity | Precision | NPV |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Majority baseline | [[15, 0], [5, 0]] | 75.0 | 0.0 | 100.0 | — | 75.0 |
| KNN, k=1 | [[10, 5], [4, 1]] | 55.0 | 20.0 | 66.7 | 16.7 | 71.4 |
| KNN, k=5 | [[13, 2], [5, 0]] | 65.0 | 0.0 | 86.7 | 0.0 | 72.2 |
| SVM | [[14, 1], [5, 0]] | 70.0 | 0.0 | 93.3 | 0.0 | 73.7 |

### Stratified holdout: 5 evaluated countries

Each model trained on the same 15 countries and evaluated the same 5 test countries. The test set contained four class-0 countries and one class-1 country.

| Algorithm | Confusion matrix | Accuracy | Sensitivity | Specificity | Precision | NPV |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Majority baseline | [[4, 0], [1, 0]] | 80.0 | 0.0 | 100.0 | — | 80.0 |
| KNN, k=1 | [[2, 2], [1, 0]] | 40.0 | 0.0 | 50.0 | 0.0 | 66.7 |
| KNN, k=5 | [[4, 0], [1, 0]] | 80.0 | 0.0 | 100.0 | — | 80.0 |
| SVM | [[4, 0], [1, 0]] | 80.0 | 0.0 | 100.0 | — | 80.0 |

These evaluations do not support the proposed predictive objective beyond the baseline. No tested classifier improved on the majority baseline's accuracy. High accuracy alone is misleading here: predicting class 0 for everyone already gives 75% in LOO and 80% in the selected holdout. Only LOO KNN k=1 detected any class-1 country, finding one of five while producing five false positives. All four holdout runs missed the sole class-1 test country, India.

Changing only KNN's k from 1 to 5 increased accuracy from 55% to 65% in LOO and from 40% to 80% in holdout. The dataset, preprocessing and evaluated countries stayed fixed within each comparison. However, the LOO sensitivity fell from 20% to 0%. The higher accuracy therefore does not demonstrate improved identification of substantial mortality reductions.

With five holdout countries, one additional error changes accuracy by 20 percentage points. Sensitivity in that holdout is determined by one positive country. LOO evaluates more predictions, but its training sets overlap and it is still internal validation. Generalisation to other countries or later periods has not been tested. The retrospective target also depends on starting mortality and the chosen threshold. The results describe these settings; they do not establish that the early indicators cause later improvement, or that different models could never be useful.

![Classification with four LOO runs, confusion matrix, metrics and comparisons](img/lab5-classification.jpg)

## How the application was assembled and checked

The DAL was extended first to return one mean per country and indicator. Statistical functions and their known-result tests were added next. ML parameter metadata, fold-based preprocessing and metric calculations were implemented separately. Controllers and response models then exposed those plain results through the REST API. Server-side Plotly figures were verified before adding the browser forms, result tables and run comparison in separate frontend changes.

In Lab 4, JavaScript received period-average values and built a Chart.js configuration. In Lab 5, Python Plotly builds the statistical and confusion figures, including their axes, labels and traces. Those figure objects travel to the browser as JSON and Plotly.js renders them. The comparison of browser-held runs remains a client-built graph because that history exists only in browser memory and is cleared by reloading.

The [verification script](../scripts/check_lab5.py) passed 28 live HTTP checks. It checked the existing pages, new page shells, API documentation, locally served Plotly.js, statistical responses, algorithm metadata and expected 404/422 errors, including oversized integers and the lower threshold limit. It evaluated four model settings under both validation methods, independently recounted each confusion matrix and recomputed all five metrics from the country predictions. The evidence includes the exact requests, results and misclassified countries; large Plotly templates are replaced with compact figure metadata.

With the project's Python environment active and the local database and web server running, reproduce the checks with:

```text
python scripts/check_lab5.py
python -m pytest -q --basetemp=tmp/pytest
python -m ruff check app etl scripts tests migrations
npm test
```

The HTTP check reads existing observations and evaluates models in memory. It does not import data, update database rows or persist experiments.

Final verification on 2026-12-02: **218 Python tests passed**, including both opt-in legacy integration tests in temporary PostgreSQL schemas; **29 JavaScript tests passed**; Ruff and dependency checks passed. Browser checks confirmed the real scatter plot and tables, metadata-generated KNN/SVM controls, four LOO runs, parameter changes, comparison selection and no classification-page console errors. The screenshots above show those real browser results.

The [database check](evidence/lab5-database-check.json) confirmed unchanged production data: 4,309 observations, 335 retained outlier flags, 36 import logs, 20 observed countries and zero duplicate keys. Schema revision remains `0002`.

A follow-up review against Tasks 5.1–5.5 found no omitted mandatory feature. It reproduced two uncovered input defects: huge integer parameters caused HTTP 500, and a required field inside collapsed settings stayed hidden when native validation blocked submission. Both were corrected with failing-before/passing-after regression tests; browser verification confirmed that the invalid field is revealed and focused, and that evaluation succeeds after correction. The threshold limits now agree across HTML, JavaScript, the API schema and the service. Statistical estimates and all eight model evaluations remain unchanged.
