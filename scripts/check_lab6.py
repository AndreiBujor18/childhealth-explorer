"""Reproduce the five predeclared runs and independently check the paired predictions."""
import json
from math import isclose, sqrt
from pathlib import Path
from statistics import mean

import requests

ROOT = Path(__file__).resolve().parents[1]
BASE = 'http://127.0.0.1:8000'
FORECAST_URL = BASE + '/api/ml/forecast/evaluations'
COUNTRY_COUNT = 20
FIRST_YEAR = 2000
TEST_YEAR = 2023
SETTINGS = [
    {'algorithm': 'naive'},
    {'algorithm': 'forest'},
    {'algorithm': 'forest', 'lags': 1},
    {'algorithm': 'forest', 'parameters': {'max_depth': 4}},
    {'algorithm': 'forest', 'parameters': {'min_samples_leaf': 1}},
]


def check_scores(predictions, reported_scores, prediction_key):
    observed_mean = mean(row['actual'] for row in predictions)
    total_sum_of_squares = sum((row['actual'] - observed_mean) ** 2 for row in predictions)
    errors = [row['actual'] - row[prediction_key] for row in predictions]
    residual_sum_of_squares = sum(error ** 2 for error in errors)

    expected_scores = {
        'mae': mean(abs(error) for error in errors),
        'rmse': sqrt(residual_sum_of_squares / len(predictions)),
        'r2': 1 - residual_sum_of_squares / total_sum_of_squares,
    }
    for metric, expected in expected_scores.items():
        reported = reported_scores[metric]
        assert isclose(reported, expected, abs_tol=1e-10), (prediction_key, metric, reported, expected)


def check_test_year(report, lag_count):
    predictions = report['predictions']
    countries = {row['country_iso3'] for row in predictions}
    assert len(countries) == len(predictions) == COUNTRY_COUNT
    assert report['test_year'] == TEST_YEAR
    assert report['next_year'] == TEST_YEAR + 1

    # Each pilot country has a complete series. The first few years supply inputs only.
    first_training_year = FIRST_YEAR + lag_count
    training_years = TEST_YEAR - first_training_year
    assert report['training_count'] == COUNTRY_COUNT * training_years
    check_scores(predictions, report['metrics'], 'predicted')
    check_scores(predictions, report['baseline'], 'naive')


def check_paired_predictions(predictions, reference_predictions):
    for row, reference in zip(predictions, reference_predictions, strict=True):
        assert row['country_iso3'] == reference['country_iso3']
        assert row['actual'] == reference['actual']
        assert row['naive'] == reference['predicted']


def check_explanation(report):
    explanation = report['explanation']
    total_contribution = sum(effect['contribution'] for effect in explanation['effects'])
    reconstructed_forecast = explanation['base_value'] + total_contribution
    assert isclose(reconstructed_forecast, report['predicted'], abs_tol=1e-4)


def count_improved_countries(predictions):
    improved_count = 0
    for row in predictions:
        model_error = abs(row['predicted'] - row['actual'])
        baseline_error = abs(row['naive'] - row['actual'])
        if model_error < baseline_error - 1e-10:
            improved_count += 1
    return improved_count


def evaluate(settings):
    body = {'country_iso3': 'ROU', 'indicator_code': 'SH.DYN.MORT', 'lags': 3, **settings}
    body['explain'] = body['algorithm'] == 'forest'
    response = requests.post(FORECAST_URL, json=body, timeout=60)
    response.raise_for_status()
    report = response.json()
    check_test_year(report, body['lags'])
    if body['explain']:
        check_explanation(report)

    # Check the charts, then omit their Plotly payloads from the saved evidence.
    for figure_name in ('figure', 'waterfall_figure', 'importance_figure'):
        figure = report.pop(figure_name)
        expected = figure_name == 'figure' or body['explain']
        assert bool(figure and figure['data']) == expected

    report['improved_countries'] = count_improved_countries(report['predictions'])
    report['request'] = body
    return report


def check_invalid_requests():
    invalid_requests = [
        ({'algorithm': 'missing'}, 404),
        ({'algorithm': 'naive', 'explain': True}, 422),
        ({'algorithm': 'forest', 'lags': 0}, 422),
    ]
    for body, expected_status in invalid_requests:
        response = requests.post(FORECAST_URL, json=body, timeout=15)
        assert response.status_code == expected_status


def run():
    for path in ('/', '/analysis', '/period-averages', '/classification', '/forecast', '/api/docs',
                 '/api/openapi.json', '/api/ml/regressors'):
        requests.get(BASE + path, timeout=15).raise_for_status()

    reports = [evaluate(settings) for settings in SETTINGS]
    baseline, *forest_reports = reports
    for report in forest_reports:
        check_paired_predictions(report['predictions'], baseline['predictions'])
    for settings, report in zip(SETTINGS, reports, strict=True):
        print(settings, report['metrics'], report['predicted'], report['improved_countries'])

    check_invalid_requests()
    evidence_path = ROOT / 'docs/evidence/lab6-forecasts.json'
    evidence_path.write_text(
        json.dumps(reports, indent=2, ensure_ascii=False, allow_nan=False) + '\n',
        encoding='utf-8',
    )


if __name__ == '__main__':
    run()
