# ChildHealth Explorer

**Childhood Vaccination, Socioeconomic Conditions, and Under-Five Mortality**

An individual global health project studying associations between vaccination coverage, economic resources, basic services and under-five mortality. It uses public country-level aggregates, with no patient records. The approved pilot covers **20 countries, 2000-2023, both sexes**. Associations are not interpreted as causal effects.

**Lab 6 adds a [Forecast page](http://127.0.0.1:8000/forecast)** with a one-year random forest prediction, a last-value comparison and optional SHAP explanations. On the 2023 test across 20 countries, carrying forward the previous rate had the lowest mean absolute error (0.3150 versus 0.3229 for the best forest). [See the results and screenshots](docs/lab6_results.md).

## Documentation

| Topic | Guide |
|---|---|
| Project overview | [Purpose, research questions and scope](docs/README.md) |
| Demonstration | [Browser tests and worked algorithm examples](docs/testing.md) |
| Getting started | [Setup](#setup-from-scratch-windows--powershell), [running the app](#run-the-application), [tests](#tests), [GitHub Actions](https://github.com/AndreiBujor18/childhealth-explorer/actions/workflows/tests.yml) |
| Design and interfaces | [Architecture and data model](docs/architecture.md), [interactive API reference](http://127.0.0.1:8000/api/docs) |
| Forecast | [Model card](docs/model_cards/forecast.md), [plan and results](docs/lab6_results.md), [evidence](docs/evidence/lab6-forecasts.json), [prompt record](docs/prompts/lab6.md) |
| Earlier analyses | [Classification and statistics](docs/lab5_results.md), [period averages](docs/lab4_results.md), [observation browser](docs/lab3_results.md) |
| Data | [Indicator definitions](docs/indicators.md), [database setup](docs/lab2_setup.md), [import and cleaning results](docs/lab2_results.md), [original study](docs/lab1.md) |

The approved 20-country, 2000-2023 dataset contains **4,309 observations and 335 retained IQR outlier flags**. The Lab 2 verification snapshot contains 18 import logs; two additional browser imports in Lab 3 increased the current log count to 36 without adding duplicate observations.

## Run the application

After the database setup below, start PostgreSQL and the application from the repository root:

```powershell
.\scripts\start-postgres.ps1
.\scripts\start-web.ps1
```

Or run `.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload`. Open **http://127.0.0.1:8000/**. Keep the server terminal running.

| Layer / responsibility | Implementation |
|---|---|
| Presentation: HTTP, HTML and JSON DTOs | `app/controllers/`, `app/templates/`, `app/views.py` |
| Services: pagination, period rules, statistics, classification, forecasting and job orchestration | `app/services/` |
| DAL: parameterized reads and writes, injected sessions | `app/repositories/` |
| Shared immutable values | `app/domain.py`, `app/analysis_domain.py`, `app/ml/domain.py`, `etl/step_result.py` |
| Classifier and regressor metadata, constructors and metrics | `app/ml/` |
| Dependency wiring / application entry | `app/dependencies.py`, `app/main.py` |
| Pipeline transaction owner | `etl/import_runner.py`; repositories never commit |
| Browser: network, model, view and controller modules | `app/static/js/` |

## Lab 6 - one-year forecast

With an existing pilot installation, update the environment with `python -m pip install -r requirements.txt` inside the project virtual environment. No reimport or new migration is needed. Open [Forecast](http://127.0.0.1:8000/forecast), keep World Bank under-five mortality and Romania, and run the last-value baseline. Select Random forest and tick **Explain the forecast with SHAP**. To reproduce the best forest set **Rows per leaf** to 1, keep 300 trees, depth 0 (unlimited) and three previous years.

One row is a country-year. Use one to five consecutive years of the same indicator from that country. The last observed year is held out for all countries. Only after scoring does the service refit on all complete rows and predict the following year. With the pilot, the test is 2023 and the forecast is 2024. The table compares MAE, RMSE and R² on the same countries. Python Plotly supplies the history, global importance and local waterfall. SHAP attributes the forest output to earlier values. It cannot infer the causes of mortality.

- `GET /api/ml/regressors` returns the available models, parameter limits and explanation support.
- `POST /api/ml/forecast/evaluations` accepts a JSON request such as `{"algorithm":"forest","country_iso3":"ROU","indicator_code":"SH.DYN.MORT","lags":3,"parameters":{"min_samples_leaf":1},"explain":true}`. An unknown model or series returns 404. Bad settings, insufficient data and SHAP for the naive method return 422.

## Lab 5 - statistical analysis and classification

Install the current requirements in the project environment before starting the application. No new import or database migration is needed.

On [Analysis](http://127.0.0.1:8000/analysis), run the default 2015–2019 comparison: measles vaccination versus World Bank under-five mortality, adjusted for log10 GDP PPP. Each point is one country mean. The table explains Pearson/Spearman correlations, regression slopes, 95% confidence intervals, p-values and R², with available-year counts and exclusions.

On [Classification](http://127.0.0.1:8000/classification), choose leave-one-out and run the baseline, KNN with k=1, KNN with k=5, then SVM. Controls are generated from backend parameter descriptions. The fixed default target is at least a 50% reduction in mortality from 2000–2004 to 2015–2019. Only early vaccination, log10 GDP and health spending are features. Imputation and scaling are fitted inside each training fold. Holdout is the second validation option; its seed and test fraction are configurable.

The pilot supplies **20 country samples**, despite having 4,309 yearly observations. There are 5 positive and 15 negative countries. On leave-one-out, baseline accuracy is 75%, KNN k=1 is 55%, KNN k=5 is 65%, and SVM is 70%. **These classifiers did not improve on the baseline.** The statistical association and the unsuccessful classification experiment answer different questions; neither establishes causation or reliable global prediction.

| Endpoint | Responsibility |
|---|---|
| `GET /api/analysis/relationship` | Country values, statistics, exclusions and a Python-built Plotly figure |
| `GET /api/ml/algorithms` | Algorithm and parameter descriptions; no database access |
| `POST /api/ml/classification/evaluations` | Settings, confusion matrix, five metrics, predictions and figure; no stored experiment |

Unlike Lab 4's browser-built Chart.js configuration, Python Plotly now constructs the analysis and confusion figures, including axes and labels, before serialising them to JSON. The browser renders these objects using the matching Plotly.js served locally from the Python package. The session comparison chart is built in the browser because its run history lives there. Reloading clears that history. Tables remain usable if a figure fails to render. [Plotly documents this figure/JSON representation](https://plotly.com/python/creating-and-updating-figures/).

[Plan and interpreted results](docs/lab5_results.md), [AI prompt and commit record](docs/prompts/lab5.md), and [28 live HTTP checks](docs/evidence/lab5-http-checks.json) document Tasks 5.1–5.5. Nested cross-validation, persisted experiments and a third analysis are optional and excluded from this delivery. There is no separate report PDF.

## Lab 4 - period comparisons and REST

Open **http://127.0.0.1:8000/period-averages**. The defaults are DTP3 vaccination,
five European study countries, and 2000-2023 in five-year periods. Change the
indicator, region, years, period length or countries to update the comparison.
Up to eight countries can be drawn at once. Keyboard selection retains focus.

| GET endpoint | Response |
|---|---|
| `/api/regions` | Region names |
| `/api/countries?region=...` | Country ISO3 codes and plain names; omit region for all observed countries |
| `/api/indicators` | Source-specific indicator codes and labels |
| `/api/indicators/{code}/period-averages` | Indicator, periods and aligned country series |
| `/api/docs` | Interactive Swagger UI |
| `/api/openapi.json` | OpenAPI schema; only JSON endpoints appear |

Example: [DTP3 for Romania and France](http://127.0.0.1:8000/api/indicators/IM_DTP3/period-averages?country=ROU&country=FRA).
Repeat `country` for each ISO3 code. Defaults: `first_year=2000`, `last_year=2023`,
`period_years=5`. The API accepts at most 20 distinct countries, ordered years
within 1900-2100, and periods of at least one year. Unknown indicators return
JSON 404; invalid requests return JSON 422. An omitted country list returns no
series; known countries without observations retain null values for every period.

PostgreSQL computes averages of available BTSX annual values. The service rounds
half up to two decimals and the DTO sends JSON numbers, not Decimal strings.
Nulls remain gaps in the line and dashes in the table. Chart.js 4.4.1 loads from
jsDelivr as in the lab; its failure leaves the table usable with a notice. No
frontend build is required. The page follows light/dark preferences and avoids
chart animation. Only `api-client.js` calls fetch; the model has no DOM; the view
draws; the controller cancels stale requests.

[Lab 4 results](docs/lab4_results.md), [checklist](docs/lab4-checklist.md) and
[prompt record](docs/prompts/lab4.md) document the implementation. The user
excluded the PDF's references to tasks without statements and approved using our
existing topic instead of the example's life expectancy. No new source data or
schema migration is required, and there is no separate report PDF.

## Preserved Lab 3 functionality

[Lab 3 results](docs/lab3_results.md) contain the three required screenshots, the request call chain, the region demonstration, sex-filter tests and the architecture-test failure demonstration. See the [checklist](docs/lab3-checklist.md), [layer guide](docs/lab3_layers.md) and [prompts](docs/prompts/lab3.md).

Useful URLs: [Romania 2023](http://127.0.0.1:8000/?country=ROU&year_from=2023&year_to=2023), [Sub-Saharan Africa](http://127.0.0.1:8000/?region=Sub-Saharan+Africa). `GET /actions/extract` and `GET /actions/load` return 405: only the explicit POST buttons run these actions. The sex filter supports BTSX/MLE/FMLE; live male/female filters are empty because the pilot uses BTSX totals. The required one-male-row test runs against an isolated synthetic fixture, never fabricated production data.

## Lab 2 deliverables



| Requirement | Deliverable |
|---|---|
| Extraction and saved-file transformation | `etl/extract_*.py`, `etl/transform_*.py`, `config/lab2_indicators.json` |
| Task 2.1: exploration and missingness | [Executed notebook](notebooks/lab2_exploration.ipynb), [evidence](docs/evidence/lab2-exploration.json) |
| Task 2.2: cleaning, retained IQR flags and migration | `etl/clean.py`, `migrations/`, [counts and explanations](docs/lab2_results.md) |
| Task 2.3: two idempotent imports | `etl/load.py`, `etl/import_*.py`, [two-run evidence](docs/evidence/lab2-imports.json) |
| Task 2.4: seven SQL checks and three source comparisons | [Queries](db/lab2_checks.sql), [results](docs/lab2_results.md) |
| Reproduction | This README and the [detailed guide](docs/lab2_setup.md) |
| AI assistance and delivery review | [Prompts and commit trace](docs/prompts/lab2.md), [checklist](docs/lab2-checklist.md) |

Lab 2 is preserved on [`master`](https://github.com/AndreiBujor18/childhealth-explorer/tree/master) at its submitted version. **Labs 3–6 are delivered on `main`**. The earlier [`codex/lab3-ui-prototype`](https://github.com/AndreiBujor18/childhealth-explorer/tree/codex/lab3-ui-prototype) branch is a historical design reference. No separate report PDF is required for Labs 2–6.

## Setup from scratch (Windows / PowerShell)

Install Python 3.12+ and Git, then run:

```powershell
git clone https://github.com/AndreiBujor18/childhealth-explorer.git
cd childhealth-explorer
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

`requirements.txt` gives dependency ranges; `requirements-lock.txt` pins the active Lab 6 application, statistics, ML and test environment verified with Python 3.14.6 on Windows. Notebook tools are optional in `requirements-notebook.txt`; historical diagram/report tools are in `requirements-design.txt`.

For a new local PostgreSQL installation, download the **Windows x86-64 ZIP** from the [official EDB page](https://www.enterprisedb.com/download-postgresql-binaries), extract `pgsql` into `.local/pgsql`, then run:

```powershell
.\.venv\Scripts\python.exe -m scripts.setup_postgres
.\.venv\Scripts\python.exe -m scripts.migrate_database
.\.venv\Scripts\python.exe -m alembic check
```

If PostgreSQL is already installed, create a project user/database, copy `.env.example` to `.env`, set `DATABASE_URL`, and run the migration instead. Existing Lab 1 databases are verified before stamping the baseline and adding `is_outlier`; existing observations are preserved.

The portable setup uses `global_health`, user `gh_user`, localhost port 5432 (or 5433 if 5432 was occupied during setup). Random credentials are kept in `.env`; the administrator password is in `.local/postgres-admin-password.txt`. Both are ignored. Data is in `.local/pgdata`, separate from the binaries. For later sessions, start PostgreSQL with `.\scripts\start-postgres.ps1`.

To use pgAdmin with the portable installation:

```powershell
.\.venv\Scripts\python.exe -m scripts.setup_pgadmin
.\scripts\start-pgadmin.ps1
```

Open `http://127.0.0.1:5051/`; the server is registered in a separate local profile. Keep pgAdmin running during the session. See [database setup](docs/postgresql.md) for details. Stop PostgreSQL afterwards with `.\scripts\stop-postgres.ps1`.

## Extract and explore

```powershell
.\.venv\Scripts\python.exe -m etl.extract
```

Validated snapshots and URL/hash metadata are saved under `data/raw/<source>/`, outside Git. Existing snapshots are reused; add `--refresh` to deliberately replace them. Transformations read local files without API calls. Downloads validate response shapes, follow pagination and fail on HTTP errors. The [guide](docs/lab2_setup.md) explains provider-specific filters and units.

The committed notebook includes real outputs. To rerun it interactively:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-notebook.txt
.\.venv\Scripts\python.exe -m ipykernel install --prefix .venv --name childhealth --display-name "Python (ChildHealth Explorer)"
.\.venv\Scripts\python.exe -m jupyter lab
```

Open `notebooks/lab2_exploration.ipynb` and select the ChildHealth kernel. It displays head/info/missingness for all nine series, distinguishing missing measurements from absent country-year combinations.

## Clean, import and verify

With PostgreSQL running and migrations applied:

```powershell
.\.venv\Scripts\python.exe -m scripts.profile_cleaning
.\.venv\Scripts\python.exe -m scripts.verify_imports
.\.venv\Scripts\python.exe -m scripts.check_lab2_data
.\.venv\Scripts\python.exe -m scripts.compare_lab2_sources
```

`verify_imports` intentionally loads the snapshots twice and records the result in `docs/evidence/lab2-imports.json`. For a normal single import, use `python -m etl.import_all` in the project environment. Individual commands are `etl.import_worldbank`, `etl.import_who`, `etl.import_owid` and `etl.import_unicef`; World Bank must run first to populate the country catalog.

Each indicator reports normalized input, clean, rejected, loaded, new and updated rows. Rule logs explain exclusions. Most exclusions select the study's countries/years; IQR outliers are retained. `rows_loaded` counts processed upserts, so a repeated import reports updates and zero new rows. An indicator's data and success log commit together or both roll back. Further runs add logs while preserving observations for unchanged snapshots.

The historical Lab 2 SQL checker is read-only and executes [lab2_checks.sql](db/lab2_checks.sql), which can also be opened in pgAdmin. Re-running verification updates its evidence files and import logs. The source comparison needs internet access and retrieves fresh official API/CSV exports for Romania, 2023. [Results](docs/lab2_results.md) explain every check, coverage gap, outlier count and source comparison.

## Tests

For a short demonstration, see [Testing the interface and algorithms](docs/testing.md). With the pilot running and the optional Playwright module installed, `npm.cmd run demo:ui` shows the four browser tests in Chrome. Use `npm.cmd run test:ui` to run them headlessly. The regular JavaScript suite needs no installation.

With PostgreSQL running, use the project environment for the full check. `pytest-cov` measures statements and branches in `app/` and `etl/`. The current combined floor is 85%. For a separate test server, point both `DATABASE_URL` and `TEST_DATABASE_URL` at that server before running. Tests use isolated schemas. CI provisions a fresh PostgreSQL 16 service.

```powershell
$env:LAB2_TEST_DATABASE='1'
.\.venv\Scripts\python.exe -m pytest --cov --cov-report=term-missing
Remove-Item Env:LAB2_TEST_DATABASE
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m ruff check app etl scripts tests migrations
npm test
```

With the local server and imported pilot, `.\.venv\Scripts\python.exe -m scripts.check_lab6` reproduces the five runs and updates [forecast evidence](docs/evidence/lab6-forecasts.json). It independently checks the errors, SHAP sums and paired rows without writing to the database.

### Earlier checks

```powershell
.\.venv\Scripts\python.exe -m pytest -q --basetemp=tmp/pytest
.\.venv\Scripts\python.exe -m ruff check app etl scripts tests migrations
```

Repository tests use temporary schemas and skip an unavailable PostgreSQL server.
To also include the two opt-in legacy Lab 2 integration tests:

```powershell
$env:LAB2_TEST_DATABASE='1'
.\.venv\Scripts\python.exe -m pytest -q --basetemp=tmp/pytest-integration
Remove-Item Env:LAB2_TEST_DATABASE
```

The JavaScript module tests use Node.js 22+ and built-in modules only. Run them with `npm test`. With the app running, execute
`.\.venv\Scripts\python.exe -m scripts.check_lab4` for 19 read-only HTTP checks.
This refreshes `docs/evidence/lab4-http-checks.json`; it never imports data.
For Lab 5, run `.\.venv\Scripts\python.exe -m scripts.check_lab5` for 28 read-only HTTP checks and eight classifier evaluations. It refreshes `docs/evidence/lab5-http-checks.json` and independently recounts each confusion matrix and metric from the held-out predictions.

## Sources and interpretation

The mandatory providers are **WHO, World Bank and Our World in Data**. UNICEF is retained for vaccination coverage. WHO/OWID mortality series supplement the World Bank target for comparison; providers can redistribute the same UN IGME estimates, so these are not independent extra training observations.

- [WHO GHO OData](https://www.who.int/data/gho/info/gho-odata-api): under-five mortality, with age/wealth dimensions checked explicitly.
- [World Bank API](https://datahelpdesk.worldbank.org/knowledgebase/articles/898581-api-basic-call-structures): mortality, GDP PPP, health expenditure, water, sanitation and non-aggregate country metadata.
- [OWID chart API](https://docs.owid.io/projects/etl/api/chart-api/): mortality CSV and unit metadata; deaths per 100 births are multiplied by 10 to match per 1,000 births.
- [UNICEF SDMX](https://data.unicef.org/sdmx-api-documentation/): DTP3 and first-dose measles coverage.

Definitions, attribution, provider terms, processing and retrieval dates are recorded in the guide/snapshots. Missing values are not converted to zero. Pilot IQR flags do not establish clinical abnormality or causality.

## Libraries and commits

FastAPI handles routes and dependency injection, Pydantic defines public JSON DTOs, Uvicorn serves the app, Jinja2 renders HTML, and httpx2 supports presentation tests. SQLAlchemy defines models and upserts; psycopg connects to PostgreSQL; python-dotenv loads local settings. Requests/urllib3 handle HTTP and retries. Pandas/NumPy transform and clean tables; Alembic manages migrations. Pytest/Ruff verify Python code. Chart.js renders client-side lines; JavaScript uses browser-native modules. Jupyter is optional for exploration; ReportLab/PDF tools remain optional Lab 1 authoring dependencies.

Lab 5 uses SciPy for correlations, statsmodels for OLS and confidence intervals, scikit-learn for fold-local preprocessing and classification, and Plotly for server-built figures. These dependencies are introduced with the functionality that uses them. DAL, statistics, algorithm registry/metrics, classification service, figures, each REST contract, browser modules and page shells are separate tested commits; backend and frontend changes are not mixed.

The four Lab 1 and five Lab 2 commits are preserved. Lab 3 uses separate commits for DAL, service, presentation, pipeline actions, sex filtering and verification. Two specific fixes identify their actual defects: trailing spaces in region metadata and unreadable import counts on narrow screens. Each implementation step includes its documentation and prompt trace. `.env`, `.local/` and `data/raw/` remain outside Git.

## Historical Lab 1

The [checklist](docs/lab1-checklist.md), [report](output/pdf/Lab-1-Report-ChildHealth-Explorer.pdf), [architecture](docs/architecture.md), [indicator catalog](docs/indicators.md) and [submission record](docs/submission-lab1.md) document the original stage. Its five tables were empty at submission; that schema dump and evidence remain historical snapshots. Current schema changes are in the migration chain; current data checks are the Lab 2 commands above.
