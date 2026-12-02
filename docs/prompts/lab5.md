# Lab 5 — AI assistance record

Tool and model: Codex desktop, GPT-6 family; the exact serving variant is not exposed in this session. Date: 2026-12-02. Implementation is AI-assisted; no independently written student code is claimed. Commit titles below identify the commits containing each result; `git log --oneline` resolves them without self-referential hashes.

## Prompt 1 — laboratory review

Exact user text:

> Între timp, analizează cu atenție noul laborator

Result: read-only review of the attached 20-page Lab 5 PDF, independent topic/data suitability review, and a proposed statistical relationship and ML classification task. No application changes from this prompt alone.

## Prompt 2 — lecturer's clarification

Exact user text:

> Uite ce am mai prins de la profa : Să alegem 1-2 algoritmi maxim și să facem un commit
> Un commit doar la controller și un model ca să expunem datele
> La frontend, să facem pe bucățele
> Iar pe baza algoritmului ales, pot să reglez parametrii respectivi, și să facem și o analiză. Ce ne-am propus noi să demonstrăm, dacă am reușit să demonstrăm cu algoritmii propuși.
> Și tot în acest laborator, dacă data trecută am desenat cu jsân, acum se revrează cu axe, cu tabele, iar acest obiect ajunge la client. Practic, noi construim graficul pe server. Libărie specială de construit obiecte.
>  - Trebuie și să menționăm o observație de cum a făcut desenele data trecută vs cum le-am desenat acum.
>  - O măsură de regresie
>  - Cum am construit din bucățele
> Să luăm commit-ul mare al profei și să îl facem pe bucățele
> Scriem o bucățică, putem genera și teste (ex, facem o funcție pentru media unor valori, implementăm și un test prin care vedem dacă funcționează, deci știm că nu mai trebuie să modificăm acolo și putem trece la următorul nivel)

Student changes: specified incremental commits, algorithm-specific controls, server-built figures, a regression measure, and tested pieces. These constraints refine the PDF implementation rather than adding all six reference examples.

## Prompt 3 — implement the approved scope

Exact user text:

> Perfect. Poți începe treaba. Dacă ai nevoie, poți închide baza de date. Spor

Result and implementation corrections are recorded per commit below. The database is read for analysis; no reimport or production schema change is required. The pre-code plan is in `docs/lab5_results.md`.

### Data access

- Result: `app/analysis_domain.py`, `app/errors.py`, `app/repositories/analysis_repository.py`, PostgreSQL repository tests, and the checked plan.
- Commit: `Lab 5: aggregate source-specific country means for analysis`.
- Changes: keep provider-specific mortality series separate; use BTSX only and retain year coverage. No manual student code edits reported.

### Statistical service

- Result: statistical domain types, `app/services/analysis_service.py`, known-answer fake-repository tests, SciPy and statsmodels requirements.
- Commit: `Lab 5: test vaccination mortality correlations and adjusted regression`.
- Changes: the simple and adjusted regressions share a complete-case sample; GDP PPP uses log10; report confidence intervals, p-values, R², exclusions and available-year counts. Constant data, collinear controls and insufficient samples are rejected. No manual student code edits reported.

### Classifier registry and metrics

- Result: `app/ml/` domain values, baseline/KNN/SVM metadata and constructors, parameter validation, fixed-order binary metrics, library tests, and scikit-learn requirement.
- Commit: `Lab 5: describe two classifiers and verify binary evaluation metrics`.
- Changes: unknown parameter names, booleans and non-finite numeric values are rejected; an undefined metric is `None`, not zero. Both algorithms are described once for later reuse by API and UI. No manual student code edits reported.

### Leakage-free classification service

- Result: `app/services/classification_service.py`, synthetic country fixtures, service tests and extended architecture checks.
- Commit: `Lab 5: validate country classification with training-fold preprocessing`.
- Changes: fixed 50% reduction target; one sample per country; training-only imputation/scaling; holdout and leave-one-out; class and neighbour-count guards; explicit exclusions and coverage warnings. Synthetic learning tests do not imply real-data performance. No manual student code edits reported.

### Server-built figures

- Result: `app/controllers/api/figures.py`, Plotly requirement and figure contract tests.
- Commit: `Lab 5: construct Plotly scatter and confusion figures on the server`.
- Changes: presentation owns axes, labels, traces and JSON serialisation. The adjusted regression line holds the control at its sample median. Exact country/matrix tables will remain available when a graph cannot render. No manual student code edits reported.

### Statistical REST contract

- Result: `analysis_api.py`, `analysis_schemas.py`, shared domain-error mapping, dependency wiring and API tests.
- Commit: `Lab 5: expose statistical results through a typed REST controller`.
- Changes: the controller calls only the injected service; numeric response models include exclusions, coverage and the Python-built figure. Invalid requests become JSON 422 and unknown indicators JSON 404. No manual student code edits reported.

### Classification REST contract

- Result: `ml_api.py`, `ml_schemas.py`, service wiring, forbidden-dependency test fixtures and ML API tests.
- Commit: `Lab 5: expose classifier metadata and evaluation response models`.
- Changes: metadata can be read without opening the database. The request model is strict, unknown algorithms return 404, invalid settings return 422, and raw non-finite JSON inputs still yield a serialisable validation error. Responses include numeric metrics, prediction rows and a server-built confusion figure. No manual student code edits reported.

### Statistical browser modules

- Result: `analysis-model.js`, `analysis-view.js`, `analysis-page.js`, shared API-client extensions and Node tests.
- Commit: `Lab 5: display statistical tables and server figures through client modules`.
- Changes: models validate without touching the DOM, only the shared API client uses fetch, and views render exact tables and supplied figures. Abort plus request identity prevents old responses replacing new settings. A versioned API-client import avoids reusing the Lab 4 cached module, observed during real browser verification. No manual student code edits reported.

### Classification browser modules

- Result: `classification-model.js`, `classification-view.js`, `classification-page.js`, and model/controller Node tests.
- Commit: `Lab 5: configure classifiers and compare evaluation runs in browser memory`.
- Changes: metadata generates parameter inputs, results explain each metric, and history preserves completed settings/results without server persistence. Selection controls the local comparison chart; changed settings are marked. Hidden holdout fields are normalised for leave-one-out. Undefined metrics remain gaps, not fabricated zeroes. No manual student code edits reported.

### Pages, navigation and matching Plotly.js

- Result: `lab5_page_controller.py`, the two HTML shells, shared navigation, scoped responsive CSS and page/asset tests.
- Commit: `Lab 5: add accessible analysis pages with locally served Plotly`.
- Changes: the shells work without database access, Plotly.js is served from the installed Python package so the versions match without a CDN, and figures use a light paper surface for legibility in either system theme. Both pages link back to the existing observations and period averages. No manual student code edits reported.

### Reproducible live verification

- Result: `scripts/check_lab5.py` and `docs/evidence/lab5-http-checks.json`.
- Commit: `Lab 5: verify live analyses and independently recount classifier metrics`.
- Changes: 25 read-only HTTP checks include eight real evaluations under shared data/split settings. Confusion matrices and all five metrics are recomputed independently from predicted-country rows. No tested classifier beats the baseline; no threshold or seed was changed to conceal that result. No manual student code edits reported.

### Enforce the metadata service boundary

- Result: algorithm descriptions are obtained through a database-independent service method; architecture checks also forbid estimator/metric library imports in controllers.
- Commit: `Lab 5: route classifier descriptions through the service layer`.
- Correction: the first metadata controller read the algorithm registry directly. Routing it through the service applies the student's presentation-to-service rule to metadata as well as evaluations, while keeping the endpoint independent of database availability. No manual student code edits reported.

### Real results and final delivery

- Result: `docs/lab5_results.md`, two real browser screenshots, unchanged database-count evidence, current English README and the required dependency closure in `requirements-lock.txt` (optional notebook packages excluded).
- Commit: `Lab 5: document measured results limitations and verified delivery`.
- Checks: 207 Python tests including opt-in PostgreSQL integration, 26 JavaScript tests, 25 live HTTP checks, Ruff and pip dependency checks. Independent service/API/UI reviews found no unresolved correctness issue. The statistical association is present in the selected sample; the classifiers do not improve on the majority baseline under the documented settings. No manual student code edits reported.

## Prompt 4 — careful follow-up review

- Tool and model: same Codex desktop session and GPT-6 family as above.
- Date: 2026-12-02.
- Exact user text:

> Mai verifică o dată cu atenție tot ce ai făcut. Poate ai omis ceva sau poți îmbunătăți altceva (deși, cum a zis și profa, dacă am făcut test și a fost bine, atunci nu am mai avea ce îmbunătăți)

### Classifier numeric validation

- Result: `app/ml/algorithms.py`, `app/controllers/api/ml_schemas.py`, algorithm/API regression tests, and extended live HTTP evidence.
- Commit: `Lab 5: return 422 for oversized classifier parameters`.
- Actual defect: converting an arbitrarily large Python integer through `math.isfinite` raised `OverflowError`, causing HTTP 500 for KNN k or SVM C. Eight regression cases reproduced the defect before the fix. Integer inputs now reach range validation without overflowing. The API threshold minimum is also aligned with the service's existing 0.001 limit.
- Checks: existing NaN/Infinity/type tests and valid boundary cases still pass; the live audit now has 28 checks, including oversized integers and the lower threshold limit. No source observations, algorithms, training settings or measured results were changed. No manual student code edits reported.

### Reveal invalid fields before native form validation

- Result: classification view/controller/model, HTML field bounds and browser-model/controller regression tests.
- Commit: `Lab 5: reveal invalid inputs inside collapsed classification settings`.
- Actual defect: clearing a required year, collapsing the advanced settings and clicking Evaluate left the field hidden, with no useful error message or focused input. A captured native `invalid` event now opens the containing details and reports the validation message. The browser then focuses the invalid field. Input/model threshold bounds match the API and service, and versioned imports load the corrected browser modules.
- Checks: two new event regressions failed before the handler existed; native browser reproduction now reveals/focuses the field, and correcting the year allows a normal evaluation. The threshold boundary test covers both accepted and rejected values. All 29 JavaScript tests pass. No manual student code edits reported.

### Follow-up review evidence

- Result: current README and task results reflect 218 Python tests, 29 JavaScript tests and 28 live HTTP checks; the prose date refers readers to the evidence timestamp rather than an older run's time.
- Commit: `Lab 5: record regression review and updated verification counts`.
- Checks: the complete Python suite, including temporary-schema integration tests, passed after both corrections; Ruff passed; browser recovery was reproduced; the eight model evaluations and statistical estimates stayed identical. Independent requirement, backend and frontend reviews found no omitted mandatory feature or unresolved material defect. No manual student code edits reported.
