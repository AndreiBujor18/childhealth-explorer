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
