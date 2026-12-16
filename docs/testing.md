# Demonstrating the interface and algorithms

Run the commands below from the repository root in PowerShell. Start with the [project questions](README.md), show one browser interaction, then open a test with an answer you can calculate by hand.

## 1. Show the real interface in Chrome

The [four browser tests](../tests/browser/pilot.cjs) use Playwright to interact with Chrome. They use the actual pages, API and imported 20-country pilot at `http://127.0.0.1:8000`. They do not download data or run imports.

**Before the demonstration**, start [PostgreSQL and the web server](../README.md#run-the-application). Keep the server running and open a second terminal. On a fresh machine with Chrome and Node.js 22+ installed, install the optional browser test dependency once.

```powershell
npm.cmd install --no-save --no-package-lock --ignore-scripts --no-audit --no-fund playwright@1.62.1
```

**During the demonstration**, run the visible version. It pauses briefly at each result and closes Chrome automatically.

```powershell
npm.cmd run demo:ui
```

| Action in Chrome | What must happen |
|---|---|
| Request six previous years, then correct the field to three | Chrome blocks six without sending a forecast request. Three sends one request and shows Romania's last-value forecast of 6.9 for 2024. |
| Select Random forest, set Rows per leaf to 1 and enable SHAP | The forecast is 6.7417. The explanation lists 2023, 2022 and 2021. Switching back to Last value hides the previous results and removes the forest settings. |
| Clear the first year, close the classification settings and submit | The section reopens, the validation message is visible and no run enters the history. |
| Compare the majority rule, KNN with five neighbours and SVM | Leave-one-out evaluates the same 20 countries each time. The page shows 75%, 65% and 70% accuracy and keeps three runs until they are cleared. |

Use `npm.cmd run test:ui` for the same checks without a visible window. The expected values describe this pilot snapshot. A different dataset may give different answers.

## 2. Show how a prediction is tested

Open [the four small model tests](../tests/test_model_predictions.py). They build the same [classifiers](../app/ml/algorithms.py) and [regressors](../app/ml/regressors.py) used in the application. Each test fits a model to a tiny synthetic dataset, predicts an unseen input and checks the answer. The tests run without the web server or pilot database.

```powershell
.\.venv\Scripts\python.exe -m pytest -v tests/test_model_predictions.py
```

| Algorithm | Example and expected answer |
|---|---|
| Majority baseline | Three training labels are 0 and one is 1. Both new inputs must receive 0. |
| K-nearest neighbours (KNN) | Values 1, 4 and 6 have labels 0, 1 and 0. For input 3 the nearest value is 4, so one neighbour predicts 1. With three neighbours, two vote for 0. Only the neighbour count changes. |
| Linear support vector machine (SVM) | Values 1 and 2 belong to class 0, while 6 and 7 belong to class 1. The symmetric boundary is 4. New inputs 3 and 5 should fall on opposite sides. |
| Random forest regression | Ask ten trees for their predictions separately and calculate the mean. The forest must return that mean. In the seeded example six trees returned 5 and four returned 7, giving 5.8. |

The [last-value test](../tests/test_ml_regressors.py) also checks input order. For histories `[5, 6]` and `[8, 9]`, newest first, the expected predictions are 5 and 8.

## 3. Check how the models are evaluated

The [classification service](../app/services/classification_service.py) holds out countries. The [forecast service](../app/services/forecast_service.py) holds out an entire year. These tests check the split and how the application scores the predictions.

```powershell
.\.venv\Scripts\python.exe -m pytest -v tests/test_ml_metrics.py tests/test_ml_regressors.py
.\.venv\Scripts\python.exe -m pytest -v tests/test_classification_service.py tests/test_forecast_service.py
```

- **Check the arithmetic.** The [classification metric test](../tests/test_ml_metrics.py) starts with known labels. The confusion matrix is `[[3, 2], [1, 4]]` with actual classes on rows. Seven of ten predictions are correct. The model detects four of five positives, so sensitivity is 80%. For [regression](../tests/test_ml_regressors.py), observed values 1 and 5 and predictions 1 and 3 give absolute errors 0 and 2. The mean absolute error (MAE) is 1 and the root mean squared error (RMSE) is √2.
- **Keep test countries out of training.** The [classification tests](../tests/test_classification_service.py) record which rows reach the imputer and scaler. A 25% holdout uses 15 of 20 synthetic countries for training. In a separate eight-country example, leave-one-out fits preprocessing eight times on seven countries each.
- **Keep the future out of training.** The [forecast tests](../tests/test_forecast_service.py) record both fits. With three previous years, a missing 2016 observation also rules out 2017–2019 as targets for that country. The 2023 outcomes enter the final fit only after scoring. Another test adds the signed SHAP contributions to the base value and checks that the sum reconstructs the prediction.

## 4. Interpret the pilot results

A passing test means the checked behaviour matched the expectation. Predictive performance is a separate question.

- In the [classification results](lab5_results.md#verified-classification-results), predicting class 0 for every country gets 15 of 20 right but misses all five countries with a reduction of at least 50%. That is 75% accuracy and 0% sensitivity.
- In the [forecast comparison](lab6_results.md), the last-value rule had lower 2023 MAE than the best of four forest settings (0.3150 versus 0.3229). The 2024 value is an unscored forecast. The [saved predictions](evidence/lab6-forecasts.json) let readers inspect each country.

The [classification checker](../scripts/check_lab5.py) recounts the confusion matrix from individual predictions. The [forecast checker](../scripts/check_lab6.py) recalculates MAE, RMSE and R² and checks that both models used the same countries.

## What runs automatically

[GitHub Actions](../.github/workflows/tests.yml) runs the Python suite, including [HTML page checks](../tests/test_forecast_page.py), and the [JavaScript module tests](../tests/js/) with `npm test`. The latter simulate events and requests, including [late forecast responses](../tests/js/forecast-page.test.js). The four Chrome tests run separately on the local pilot. The [layout check](../scripts/check_forecast_layout.cjs) also checks widths of 320, 390, 768 and 1280 pixels with `node scripts/check_forecast_layout.cjs`.
