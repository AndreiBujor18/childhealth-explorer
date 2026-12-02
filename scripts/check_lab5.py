"""Read-only live HTTP verification of Lab 5, with reproducible statistical and ML evidence."""
import argparse
from datetime import datetime, timezone
import json
from math import isclose, isfinite
from pathlib import Path
from statistics import median

import requests


STATISTICS_URL = '/api/analysis/relationship'
CLASSIFICATION_URL = '/api/ml/classification/evaluations'
METRICS = ('sensitivity', 'specificity', 'precision', 'negative_predictive_value', 'accuracy')
STATISTICS_FIELDS = {
    'query', 'x_indicator', 'y_indicator', 'control_indicator', 'sample_size', 'points', 'excluded',
    'pearson', 'spearman', 'simple_regression', 'adjusted_regression', 'log10_codes', 'figure',
}
SHARED_SETTINGS = {
    'first_year': 2000, 'last_year': 2004, 'outcome_first_year': 2015, 'outcome_last_year': 2019,
    'reduction_threshold_percent': 50.0, 'test_size': 0.25, 'random_state': 42,
    'scale': True, 'imputation': 'median',
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def finite_numbers(value, context):
    if isinstance(value, float):
        require(isfinite(value), f'{context}: non-finite numeric value')
    elif isinstance(value, dict):
        for key, item in value.items():
            finite_numbers(item, f'{context}.{key}')
    elif isinstance(value, (tuple, list)):
        for index, item in enumerate(value):
            finite_numbers(item, f'{context}[{index}]')


def same_number(actual, expected, context):
    if expected is None:
        require(actual is None, f'{context}: undefined denominator must produce null')
    else:
        require(isinstance(actual, (int, float)) and not isinstance(actual, bool)
                and isclose(actual, expected, rel_tol=1e-10, abs_tol=1e-10),
                f'{context}: received {actual!r}, independently expected {expected!r}')


def figure_summary(figure):
    require(set(figure) == {'data', 'layout'}, 'Figure must contain data and layout')
    layout = figure['layout']
    return {
        'trace_types': [trace.get('type') for trace in figure['data']],
        'trace_names': [trace.get('name') for trace in figure['data']],
        'x_axis_title': layout.get('xaxis', {}).get('title', {}).get('text'),
        'y_axis_title': layout.get('yaxis', {}).get('title', {}).get('text'),
        'trace_count': len(figure['data']),
    }


class Audit:
    def __init__(self, base_url):
        self.base_url = base_url.rstrip('/')
        self.client = requests.Session()
        self.records = []

    def request(self, name, path, *, expected=200, body=None):
        method = 'POST' if body is not None else 'GET'
        response = self.client.request(method, self.base_url + path, json=body, timeout=60)
        require(response.status_code == expected,
                f'{name}: HTTP {response.status_code}, expected {expected}; {response.text[:400]}')
        is_json = 'application/json' in response.headers.get('content-type', '')
        if path.startswith('/api/') and path != '/api/docs':
            require(is_json, f'{name}: response must be JSON')
        content = response.json() if is_json else response.text
        if is_json:
            finite_numbers(content, name)
        record = {'name': name, 'method': method, 'path': path, 'status': response.status_code}
        if body is not None:
            record['request'] = body
        if expected != 200:
            record['response'] = content
        self.records.append(record)
        return content


def verify_statistics(data):
    require(set(data) == STATISTICS_FIELDS, 'Statistics response fields do not match the HTTP contract')
    points = data['points']
    require(data['sample_size'] == len(points) and len(points) >= 4, 'Statistics sample size is inconsistent')
    require(len({point['country_iso3'] for point in points}) == len(points), 'Statistics repeats a country')
    require(data['query']['control_code'] == 'NY.GDP.PCAP.PP.KD', 'Default control must use GDP PPP')
    require(data['log10_codes'] == ['NY.GDP.PCAP.PP.KD'], 'Default GDP control must be log10 transformed')
    for kind in ('pearson', 'spearman'):
        require(set(data[kind]) == {'value', 'p_value'}, f'{kind}: incorrect fields')
        require(-1 <= data[kind]['value'] <= 1 and 0 <= data[kind]['p_value'] <= 1,
                f'{kind}: invalid correlation or p-value')
    for kind in ('simple_regression', 'adjusted_regression'):
        fit = data[kind]
        require(fit['ci_low'] <= fit['slope'] <= fit['ci_high'], f'{kind}: slope outside its interval')
        require(0 <= fit['p_value'] <= 1 and 0 <= fit['r_squared'] <= 1, f'{kind}: invalid fit statistic')
    for point in points:
        for key in ('x', 'y', 'control', 'fitted', 'fitted_adjusted'):
            require(isinstance(point[key], (int, float)), f'Statistics {key} must be a JSON number')
        for key in ('x_available_years', 'y_available_years', 'control_available_years'):
            require(1 <= point[key] <= 5, f'Statistics {key} outside the default period coverage')
    figure = data['figure']
    require(len(figure['data']) == 3, 'Statistics figure must include countries and two fitted lines')
    markers, simple, adjusted = figure['data']
    require(markers['type'] == 'scatter' and markers['mode'] == 'markers', 'Country figure trace is invalid')
    require(markers['x'] == [point['x'] for point in points]
            and markers['y'] == [point['y'] for point in points], 'Figure country points differ from the table')
    ordered = sorted(points, key=lambda point: point['x'])
    require(simple['x'] == adjusted['x'] == [point['x'] for point in ordered], 'Fitted lines must sort x')
    for actual, point in zip(simple['y'], ordered, strict=True):
        same_number(actual, point['fitted'], 'Simple line')
    fit = data['adjusted_regression']
    held_control = median(point['control'] for point in points)
    for actual, x in zip(adjusted['y'], adjusted['x'], strict=True):
        expected = fit['intercept'] + fit['slope'] * x + fit['control_coefficient'] * held_control
        same_number(actual, expected, 'Adjusted line at median control')
    summary = figure_summary(figure)
    require(summary['x_axis_title'] and summary['y_axis_title'], 'Statistics figure axes need labels')
    return {**{key: value for key, value in data.items() if key != 'figure'}, 'figure_summary': summary}


def independently_score(predictions):
    cells = [[0, 0], [0, 0]]
    for item in predictions:
        actual, predicted = item['actual'], item['predicted']
        require(actual in (0, 1) and predicted in (0, 1), 'Prediction labels must be binary')
        cells[actual][predicted] += 1
    tn, fp = cells[0]
    fn, tp = cells[1]

    def ratio(top, bottom):
        return top / bottom if bottom else None

    return cells, {
        'sensitivity': ratio(tp, tp + fn), 'specificity': ratio(tn, tn + fp),
        'precision': ratio(tp, tp + fp), 'negative_predictive_value': ratio(tn, tn + fn),
        'accuracy': ratio(tp + tn, len(predictions)),
    }


def verify_classification(data, request):
    predictions = data['predictions']
    require(data['evaluated_count'] == len(predictions) > 0, 'Evaluated count differs from prediction rows')
    require(len({item['country_iso3'] for item in predictions}) == len(predictions), 'ML repeats a country')
    require(sum(data['class_counts']) == data['sample_count'], 'ML class counts differ from sample count')
    for key, expected in request.items():
        if key == 'parameters':
            require(all(data['settings'][key].get(name) == value for name, value in expected.items()),
                    'Returned algorithm parameters differ from the request')
        else:
            require(data['settings'][key] == expected, f'Returned setting {key} differs from the request')
    if request['validation'] == 'loo':
        require(data['evaluated_count'] == data['sample_count']
                and data['training_count'] == data['sample_count'] - 1, 'LOO sample counts are inconsistent')
    else:
        require(data['training_count'] + data['evaluated_count'] == data['sample_count'],
                'Holdout training and evaluation counts are inconsistent')
    for item in predictions:
        expected = int(item['reduction_percent'] >= request['reduction_threshold_percent'])
        require(item['actual'] == expected, 'Actual class does not match the fixed reduction threshold')
    matrix, metrics = independently_score(predictions)
    require(data['confusion_matrix'] == matrix, 'Confusion matrix differs from independently counted predictions')
    require(set(data['metrics']) == set(METRICS), 'Classification metrics fields do not match the contract')
    for key in METRICS:
        same_number(data['metrics'][key], metrics[key], key)
    figure = data['figure']
    require(len(figure['data']) == 1, 'Confusion figure must have one trace')
    trace = figure['data'][0]
    require(trace['type'] == 'heatmap' and trace['z'] == matrix, 'Confusion figure counts differ from predictions')
    require(trace['x'] == ['Predicted 0', 'Predicted 1'] and trace['y'] == ['Actual 0', 'Actual 1'],
            'Confusion figure must label actual rows and predicted columns')
    summary = figure_summary(figure)
    require(summary['x_axis_title'] == 'Predicted class' and summary['y_axis_title'] == 'Actual class',
            'Confusion axes are not explicit')
    return {
        **{key: value for key, value in data.items() if key != 'figure'},
        'independently_recomputed_metrics': metrics,
        'misclassified_countries': [item for item in predictions if item['actual'] != item['predicted']],
        'figure_summary': summary,
    }


def verify_live_app(audit):
    for name, path, marker in (
        ('SSR observation browser', '/', 'matching observations'),
        ('Lab 4 period averages', '/period-averages', 'period-averages-page.js'),
        ('Statistics shell', '/analysis', 'analysis-page.js'),
        ('Classification shell', '/classification', 'classification-page.js'),
        ('Interactive API documentation', '/api/docs', 'swagger-ui'),
    ):
        html = audit.request(name, path)
        require(marker in html, f'{name}: expected page content is missing')
    schema = audit.request('JSON-only OpenAPI paths', '/api/openapi.json')
    require(all(path.startswith('/api/') for path in schema['paths']), 'OpenAPI includes an HTML or asset route')
    require(STATISTICS_URL in schema['paths'] and CLASSIFICATION_URL in schema['paths'], 'New API paths missing')
    threshold = schema['components']['schemas']['ClassificationRequest']['properties']['reduction_threshold_percent']
    require(threshold.get('minimum') == 0.001 and threshold.get('maximum') == 100,
            'The documented threshold limits must match service validation')
    javascript = audit.request('Locally bundled Plotly.js', '/assets/plotly.js')
    require('plotly.js' in javascript[:1000].lower(), 'The local asset does not contain a Plotly.js header')
    statistics = verify_statistics(audit.request('Real statistical relationship', STATISTICS_URL))
    for name, suffix, status in (
        ('Unknown indicator', '?x_code=UNKNOWN', 404),
        ('Reversed statistics years', '?first_year=2020&last_year=2019', 422),
        ('Duplicate statistics indicators', '?x_code=SH.DYN.MORT', 422),
    ):
        audit.request(name, STATISTICS_URL + suffix, expected=status)
    algorithms = audit.request('Algorithm parameter metadata', '/api/ml/algorithms')
    require({item['name'] for item in algorithms} == {'baseline', 'knn', 'svm'}, 'Algorithm registry differs')
    for algorithm in algorithms:
        require(algorithm['description'], 'Algorithm help is missing')
        for parameter in algorithm['parameters']:
            require(parameter['help'] and parameter['type'] in ('integer', 'number', 'choice'),
                    'Dynamic parameter metadata is incomplete')
    runs = []
    for validation in ('holdout', 'loo'):
        evaluated_countries = None
        for label, algorithm, parameters in (
            ('Baseline', 'baseline', {}), ('KNN k=1', 'knn', {'k': 1}),
            ('KNN k=5', 'knn', {'k': 5}), ('SVM', 'svm', {}),
        ):
            body = {**SHARED_SETTINGS, 'algorithm': algorithm, 'parameters': parameters, 'validation': validation}
            result = audit.request(f'{validation}: {label}', CLASSIFICATION_URL, body=body)
            run = verify_classification(result, body)
            countries = {item['country_iso3']: item['actual'] for item in result['predictions']}
            if evaluated_countries is None:
                evaluated_countries = countries
            require(countries == evaluated_countries, 'Compared algorithms did not evaluate identical countries')
            runs.append({'label': label, 'request': body, 'result': run})
    for name, body, expected in (
        ('Unknown algorithm', {'algorithm': 'unknown'}, 404),
        ('Zero KNN neighbours', {'algorithm': 'knn', 'parameters': {'k': 0}}, 422),
        ('KNN exceeds smallest fold', {'algorithm': 'knn', 'parameters': {'k': 25}}, 422),
        ('Overlapping feature and outcome periods', {'algorithm': 'knn', 'last_year': 2015}, 422),
        ('Unknown request field', {'algorithm': 'knn', 'unexpected': True}, 422),
        ('Oversized KNN integer', {'algorithm': 'knn', 'parameters': {'k': 10**400}}, 422),
        ('Oversized SVM integer', {'algorithm': 'svm', 'parameters': {'C': 10**400}}, 422),
        ('Threshold below service minimum', {'algorithm': 'knn', 'reduction_threshold_percent': 0.0001}, 422),
    ):
        audit.request(name, CLASSIFICATION_URL, expected=expected, body=body)
    return statistics, algorithms, runs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base-url', default='http://127.0.0.1:8000')
    parser.add_argument('--output', type=Path, default=Path('docs/evidence/lab5-http-checks.json'))
    args = parser.parse_args()
    audit = Audit(args.base_url)
    try:
        statistics, algorithms, runs = verify_live_app(audit)
    except (ValueError, KeyError, TypeError, requests.RequestException) as error:
        raise SystemExit(f'Lab 5 HTTP verification failed; evidence was not updated: {error}') from error
    finally:
        audit.client.close()
    evidence = {
        'verified_at': datetime.now(timezone.utc).isoformat(), 'base_url': audit.base_url,
        'passed': len(audit.records), 'requests': audit.records,
        'statistics': statistics, 'algorithm_metadata': algorithms, 'classification_runs': runs,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(evidence, indent=2, ensure_ascii=False, allow_nan=False) + '\n',
                           encoding='utf-8')
    print(f'{len(audit.records)} live HTTP checks passed; evidence: {args.output}')
    print(f"Statistics: {statistics['sample_size']} countries, Pearson r={statistics['pearson']['value']:.6f}, "
          f"adjusted slope={statistics['adjusted_regression']['slope']:.6f}.")
    for run in runs:
        result = run['result']
        print(f"{run['request']['validation']} {run['label']}: "
              f"accuracy={result['metrics']['accuracy']:.3f}, "
              f"confusion={result['confusion_matrix']}, evaluated={result['evaluated_count']}.")


if __name__ == '__main__':
    main()
