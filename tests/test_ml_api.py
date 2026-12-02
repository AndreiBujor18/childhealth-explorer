"""ML controllers expose plain DTOs, registry metadata and server-built figures without SQL."""
import pytest
from dataclasses import replace
from app.database import get_db
from app.dependencies import get_classification_service
from app.errors import InvalidQueryError, UnknownAlgorithmError, UnknownIndicatorError
from app.ml.domain import ClassificationQuery
from app.services.classification_service import ClassificationService
from tests.synthetic_countries import synthetic_reader

URL = '/api/ml/classification/evaluations'


def use_service(client, service):
    client.app.dependency_overrides[get_classification_service] = lambda: service


def test_algorithm_metadata_is_available_without_database_or_service_creation(client):
    def forbidden():
        raise AssertionError('Algorithm metadata must not create a service or database session')

    client.app.dependency_overrides[get_db] = forbidden
    client.app.dependency_overrides[get_classification_service] = forbidden
    response = client.get('/api/ml/algorithms')
    assert response.status_code == 200
    algorithms = response.json()
    assert [item['name'] for item in algorithms] == ['baseline', 'knn', 'svm']
    k = next(parameter for parameter in algorithms[1]['parameters'] if parameter['name'] == 'k')
    assert k['type'] == 'integer' and k['minimum'] == 1 and k['maximum'] == 25
    assert k['default'] == 3 and k['label'] and k['help']
    weights = next(parameter for parameter in algorithms[1]['parameters'] if parameter['name'] == 'weights')
    assert weights['choices'] == ['uniform', 'distance']


def test_evaluation_defaults_result_dto_and_server_confusion_figure(client):
    use_service(client, ClassificationService(synthetic_reader(20)))
    response = client.post(URL, json={'algorithm': 'knn'})
    assert response.status_code == 200
    result = response.json()
    assert result['sample_count'] == 20
    assert result['evaluated_count'] == 5 and result['training_count'] == 15
    assert result['settings']['reduction_threshold_percent'] == 50
    assert result['settings']['first_year'] == 2000 and result['settings']['outcome_first_year'] == 2015
    assert result['settings']['parameters'] == {'k': 3, 'weights': 'uniform', 'metric': 'euclidean'}
    assert len(result['predictions']) == 5 and all('country_iso3' in item for item in result['predictions'])
    assert result['warnings'] and result['feature_names']
    assert len(result['confusion_matrix']) == 2 and all(len(row) == 2 for row in result['confusion_matrix'])
    heatmap = result['figure']['data'][0]
    assert heatmap['type'] == 'heatmap' and heatmap['z'] == result['confusion_matrix']
    assert result['figure']['layout']['xaxis']['title']['text'] == 'Predicted class'
    assert result['figure']['layout']['yaxis']['title']['text'] == 'Actual class'


def test_undefined_baseline_precision_is_json_null_and_parameters_are_used(client):
    repository = synthetic_reader(180)
    repository.late = [replace(row, mean=70) if index < 120 else row
                       for index, row in enumerate(repository.late)]
    use_service(client, ClassificationService(repository))
    baseline = client.post(URL, json={'algorithm': 'baseline'}).json()
    assert baseline['metrics']['precision'] is None
    response = client.post(URL, json={'algorithm': 'svm', 'parameters': {'C': 10, 'kernel': 'linear'},
                                      'validation': 'loo', 'scale': False, 'imputation': 'mean'})
    assert response.status_code == 200
    settings = response.json()['settings']
    assert settings['parameters'] == {'C': 10, 'kernel': 'linear', 'gamma': 'scale'}
    assert settings['validation'] == 'loo' and settings['scale'] is False and settings['imputation'] == 'mean'


def test_excluded_countries_and_incomplete_feature_information_are_exposed(client):
    repository = synthetic_reader(20)
    country = repository.late[0].country_iso3
    repository.late = repository.late[1:]
    use_service(client, ClassificationService(repository))
    response = client.post(URL, json={'algorithm': 'baseline'})
    assert response.status_code == 200
    result = response.json()
    assert result['sample_count'] == 19
    assert result['exclusions'][0]['country_iso3'] == country
    assert 'Missing mortality' in result['exclusions'][0]['reason']
    assert result['partially_missing_count'] > 0


@pytest.mark.parametrize('error,status', [
    (UnknownAlgorithmError('Unknown algorithm.'), 404),
    (UnknownIndicatorError('Missing source indicator.'), 404),
    (InvalidQueryError('Not enough countries.'), 422),
])
def test_domain_errors_have_explicit_json_http_statuses(client, error, status):
    class FailedService:
        def evaluate(self, query):
            raise error

    use_service(client, FailedService())
    response = client.post(URL, json={'algorithm': 'knn'})
    assert response.status_code == status and response.json() == {'detail': str(error)}


@pytest.mark.parametrize('body', [
    {}, {'algorithm': 'knn', 'unrecognised': 1}, {'algorithm': 1},
    {'algorithm': 'knn', 'test_size': 0.09}, {'algorithm': 'knn', 'test_size': 0.51},
    {'algorithm': 'knn', 'test_size': True}, {'algorithm': 'knn', 'first_year': '2000'},
    {'algorithm': 'knn', 'first_year': 2000.0}, {'algorithm': 'knn', 'random_state': True},
    {'algorithm': 'knn', 'scale': 'true'}, {'algorithm': 'knn', 'parameters': []},
    {'algorithm': 'knn', 'validation': 'nested'}, {'algorithm': 'knn', 'imputation': 'invalid'},
    {'algorithm': 'knn', 'reduction_threshold_percent': 0},
    {'algorithm': 'knn', 'reduction_threshold_percent': 0.0001},
])
def test_static_bad_request_fields_are_rejected_before_service_method(client, body):
    class ForbiddenService:
        def evaluate(self, query):
            raise AssertionError('Malformed HTTP input reached the service')

    use_service(client, ForbiddenService())
    response = client.post(URL, json=body)
    assert response.status_code == 422 and isinstance(response.json()['detail'], list)


@pytest.mark.parametrize('threshold', [0.001, 100.0])
def test_threshold_request_boundaries_match_service_limits(threshold):
    from app.controllers.api.ml_schemas import ClassificationRequest
    query = ClassificationRequest.model_validate({'algorithm': 'baseline',
                                                  'reduction_threshold_percent': threshold}).to_domain()
    assert query.reduction_threshold_percent == threshold


@pytest.mark.parametrize('body,fragment', [
    ({'algorithm': 'unregistered'}, 'Unknown'),
    ({'algorithm': 'knn', 'parameters': {'k': True}}, 'finite'),
    ({'algorithm': 'knn', 'parameters': {'k': 3.5}}, 'integer'),
    ({'algorithm': 'knn', 'parameters': {'unknown': 1}}, 'Unknown algorithm parameter'),
    ({'algorithm': 'svm', 'parameters': {'kernel': 'invalid'}}, 'kernel'),
    ({'algorithm': 'knn', 'outcome_first_year': 2004}, 'before'),
    ({'algorithm': 'knn', 'reduction_threshold_percent': 99}, 'each outcome class'),
    ({'algorithm': 'knn', 'parameters': {'k': 25}}, 'smallest training fold'),
])
def test_algorithm_specific_and_dataset_errors_are_handled_by_service(client, body, fragment):
    use_service(client, ClassificationService(synthetic_reader(20)))
    response = client.post(URL, json=body)
    assert response.status_code == (404 if body['algorithm'] == 'unregistered' else 422)
    assert fragment in response.json()['detail']


def test_nonfinite_algorithm_parameter_is_rejected_with_json_error(client):
    use_service(client, ClassificationService(synthetic_reader(20)))
    response = client.post(URL, content='{"algorithm":"svm","parameters":{"C":NaN}}',
                           headers={'Content-Type': 'application/json'})
    assert response.status_code == 422 and 'finite' in response.json()['detail']


@pytest.mark.parametrize('algorithm,parameter', [('knn', 'k'), ('svm', 'C')])
@pytest.mark.parametrize('value', [10**400, -(10**400)], ids=['huge-positive', 'huge-negative'])
def test_unbounded_integer_parameters_return_422_without_reading_data(client, algorithm, parameter, value):
    repository = synthetic_reader(20)
    use_service(client, ClassificationService(repository))
    response = client.post(URL, json={'algorithm': algorithm, 'parameters': {parameter: value}})
    assert response.status_code == 422 and 'between' in response.json()['detail']
    assert repository.calls == []


@pytest.mark.parametrize('field', ['test_size', 'reduction_threshold_percent'])
@pytest.mark.parametrize('value', ['NaN', 'Infinity', '-Infinity'])
def test_nonfinite_top_level_numbers_return_serialisable_422_errors(client, field, value):
    use_service(client, ClassificationService(synthetic_reader(20)))
    response = client.post(URL, content=f'{{"algorithm":"knn","{field}":{value}}}',
                           headers={'Content-Type': 'application/json'})
    assert response.status_code == 422
    errors = response.json()['detail']
    assert isinstance(errors, list) and errors
    assert all('input' not in error and 'ctx' not in error for error in errors)


def test_controller_converts_request_to_plain_query_before_service(client):
    calls = []
    report = ClassificationService(synthetic_reader(20)).evaluate(ClassificationQuery('baseline'))

    class CapturedService:
        def evaluate(self, query):
            calls.append(query)
            return report

    use_service(client, CapturedService())
    response = client.post(URL, json={'algorithm': 'baseline'})
    assert response.status_code == 200
    assert len(calls) == 1 and isinstance(calls[0], ClassificationQuery)
