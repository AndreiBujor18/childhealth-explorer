# ChildHealth Explorer architecture

## How observations reach the browser

```mermaid
flowchart TD
    APIs["UNICEF, World Bank, WHO, OWID"] --> Extract["Source adapters and pagination"]
    Extract --> Files["Local raw files and checksums"]
    Files --> Clean["Transform, validate and flag outliers"]
    Clean --> Import["Import runner and transaction"]
    Import --> Write["Import repository"]
    Write --> DB[(PostgreSQL)]
    Browser["Browser"] -->|HTTP| Controllers["FastAPI page and API controllers"]
    Controllers --> Services["Observation, period, analysis, classification and forecast services"]
    Services --> Read["Read repositories"]
    Read -->|SQLAlchemy queries| DB
    DB -->|Results| Read
    Read -->|Domain values| Services
    Services --> ML["Statistics, regressors, classifiers and SHAP"]
    ML -->|Numbers| Services
    Services -->|Reports| Controllers
    Controllers --> Presentation["Jinja templates, response DTOs and Plotly figures"]
    Presentation -->|HTML or JSON| Browser
    Controllers --> ETL["ETL service for explicit pipeline actions"]
    ETL --> Extract
    ETL --> Import
```

The observation browser reads PostgreSQL. External providers are contacted during extraction. The CLI and web pipeline actions share the same import logic. The import runner owns each transaction so a failed indicator cannot leave a partial update with a successful log. Repositories receive an existing SQLAlchemy session and issue queries without committing or rolling back.

## Responsibilities

- **Wiring.** `app/main.py` registers routes and static assets. FastAPI uses `app/dependencies.py` to supply services and repositories per request. Tests can substitute services or run the DAL against a temporary schema.
- **Presentation.** Controllers translate HTTP input and domain errors, render Jinja templates or return typed Pydantic response models (DTOs). The JSON endpoints appear in `/api/docs`. The presentation layer creates Plotly figures in Python. Local Plotly.js renders the resulting data and axes.
- **Services.** Domain rules, row eligibility, alignment, statistics and ML evaluation live in `app/services/`. Services return plain values. The estimator definitions and metrics in `app/ml/` have no database or browser dependencies.
- **Browser.** Only `api-client.js` sends requests. Page controllers cancel outdated requests and check their identity before rendering. Models validate and format values. Views own the DOM. Classification and forecasting share metadata-driven controls. The period chart and the session-only classifier comparison are assembled in JavaScript.

## Pages and decisions

| Page | Data path and purpose |
|---|---|
| `/` | Server-rendered, paginated observations, filters and pipeline controls. Browsing works without JavaScript. |
| `/period-averages` | SQL groups observations by period. The service aligns missing cells. The browser builds a Chart.js comparison. |
| `/analysis` | One mean per country and indicator feeds correlations and OLS. The API returns the fitted lines, statistics and country points. |
| `/classification` | Early-period features predict a thresholded reduction. Imputation and scaling are fitted on training folds. The session comparison disappears on reload. |
| `/forecast` | Annual values become calendar lags within each country. The last year scores the forest and naive rule on paired rows. A separate final fit supplies the next prediction and optional SHAP values. |

The distinction between country means and country-years determines the evaluation split. Classifiers hold out countries. The forecast holds out a year across all countries. A selected country changes the displayed forecast while the evaluation still covers all eligible countries. Models are fitted on request and no experiment records are persisted. See the [forecast model card](model_cards/forecast.md).

## Entity-relationship diagram

```mermaid
erDiagram
  SOURCE ||--o{ INDICATOR : provides
  INDICATOR ||--o{ OBSERVATION : measures
  COUNTRY ||--o{ OBSERVATION : has
  SOURCE {
    integer source_id PK
    varchar name UK
    text url
  }
  COUNTRY {
    varchar iso3 PK
    varchar iso2
    varchar name
    varchar region
    varchar income_group
  }
  INDICATOR {
    integer indicator_id PK
    integer source_id FK
    varchar code
    varchar concept_code
    varchar name
    varchar unit
    varchar age_group
  }
  OBSERVATION {
    bigint observation_id PK
    varchar country_iso3 FK
    integer indicator_id FK
    smallint year
    varchar sex
    numeric value
    boolean is_outlier
    timestamptz imported_at
  }
  IMPORT_LOG {
    integer import_id PK
    varchar source_name
    varchar indicator_code
    text url
    integer rows_loaded
    timestamptz imported_at
  }
```

`import_log` is a separate audit table without foreign keys, following the lab design.


## Data integrity

The source and code together identify a series. Shared concept codes allow discovery but do not imply comparable units or independent evidence. The target uses World Bank under-five mortality only. Observations have a unique country, indicator, year and sex key for repeatable upserts. Missing values remain distinct from zero. The ETL keeps flagged outliers and logs the source URL and row count. The current Alembic revision is `0002`. Forecasting needs no schema change.

## Verification

[Architecture tests](../tests/test_architecture.py) check imports and transaction ownership. Service tests use synthetic histories, API tests inject fake services or readers, and repository tests roll back isolated PostgreSQL schemas. The [workflow](../.github/workflows/tests.yml) checks Python coverage including branches and runs JavaScript tests. [Lab 6 results](lab6_results.md) document the real-data check separately.

The [original design](diagrams/application-architecture.svg) and [original ER diagram](diagrams/database-erd.svg) are preserved as Lab 1 artifacts.
