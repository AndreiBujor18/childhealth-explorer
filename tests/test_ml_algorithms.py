"""Metadata and estimator validation share the same registry."""
import pytest
from sklearn.dummy import DummyClassifier
from sklearn.neighbors import KNeighborsClassifier
from sklearn.svm import SVC
from app.errors import InvalidQueryError, UnknownAlgorithmError
from app.ml.algorithms import ALGORITHMS, create_estimator, get_algorithm, validate_parameters


def test_registry_contains_baseline_and_two_algorithms_with_explained_parameters():
    assert [spec.name for spec in ALGORITHMS] == ['baseline', 'knn', 'svm']
    for algorithm in ALGORITHMS:
        for parameter in algorithm.parameters:
            assert parameter.label and parameter.help
            assert parameter.default is not None
    assert isinstance(create_estimator('baseline', {}, random_state=42), DummyClassifier)
    knn = create_estimator('knn', {'k': 5, 'weights': 'distance', 'metric': 'manhattan'}, random_state=42)
    assert isinstance(knn, KNeighborsClassifier)
    assert knn.n_neighbors == 5 and knn.metric == 'manhattan' and knn.weights == 'distance'
    svm = create_estimator('svm', {'C': 10, 'kernel': 'linear', 'gamma': 'auto'}, random_state=42)
    assert isinstance(svm, SVC) and svm.C == 10 and svm.kernel == 'linear'


@pytest.mark.parametrize('name,parameters', [
    ('knn', {'k': True}), ('knn', {'k': 3.0}), ('knn', {'k': 0}), ('knn', {'k': 26}),
    ('knn', {'weights': 'none'}), ('knn', {'metric': 'invalid'}), ('knn', {'C': 1}),
    ('svm', {'C': float('nan')}), ('svm', {'C': float('inf')}), ('svm', {'C': False}),
    ('svm', {'C': '1'}), ('svm', {'C': -1}), ('svm', {'kernel': 'sigmoid'}),
    ('svm', {'gamma': 'invalid'}), ('baseline', {'k': 1}), ('knn', None),
])
def test_invalid_algorithm_parameters_are_rejected(name, parameters):
    with pytest.raises(InvalidQueryError):
        validate_parameters(name, parameters)


def test_unknown_algorithm_has_a_distinct_error():
    with pytest.raises(UnknownAlgorithmError):
        get_algorithm('unregistered')


@pytest.mark.parametrize('name,parameter', [('knn', 'k'), ('svm', 'C')])
@pytest.mark.parametrize('value', [10**400, -(10**400)], ids=['huge-positive', 'huge-negative'])
def test_unbounded_integer_parameters_are_rejected_without_float_overflow(name, parameter, value):
    with pytest.raises(InvalidQueryError, match='between'):
        validate_parameters(name, {parameter: value})


def test_defaults_and_boundaries_come_from_metadata():
    for algorithm in ALGORITHMS:
        assert validate_parameters(algorithm.name, {}) == {
            parameter.name: parameter.default for parameter in algorithm.parameters
        }
    assert validate_parameters('svm', {'C': 0.001})['C'] == 0.001
    assert validate_parameters('svm', {'C': 1000})['C'] == 1000
    assert validate_parameters('knn', {'k': 1})['k'] == 1
    assert validate_parameters('knn', {'k': 25})['k'] == 25
