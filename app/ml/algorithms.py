"""One registry drives estimator construction, parameter validation and UI metadata."""
from math import isfinite
from numbers import Real
from sklearn.dummy import DummyClassifier
from sklearn.neighbors import KNeighborsClassifier
from sklearn.svm import SVC
from app.errors import InvalidQueryError, UnknownAlgorithmError
from app.ml.domain import AlgorithmSpec, ParameterSpec


InvalidClassificationError = InvalidQueryError


ALGORITHMS = (
    AlgorithmSpec('baseline', 'Majority baseline',
                  'Always predicts the most frequent class in the training data.'),
    AlgorithmSpec('knn', 'K-nearest neighbours',
                  'Predicts from countries with the nearest early-period feature values.', (
        ParameterSpec('k', 'Neighbours (k)', 'integer', 3,
                      'Number of training countries that vote. Must fit every training fold.', 1, 25),
        ParameterSpec('weights', 'Voting weights', 'choice', 'uniform',
                      'Uniform gives each neighbour one vote; distance favours closer neighbours.',
                      choices=('uniform', 'distance')),
        ParameterSpec('metric', 'Distance metric', 'choice', 'euclidean',
                      'Euclidean measures straight-line distance; Manhattan sums absolute differences.',
                      choices=('euclidean', 'manhattan')),
    )),
    AlgorithmSpec('svm', 'Support vector machine',
                  'Separates the outcome classes using a linear or radial-basis decision boundary.', (
        ParameterSpec('C', 'Regularisation (C)', 'number', 1.0,
                      'Smaller values allow more training errors in exchange for a wider margin.', 0.001, 1000),
        ParameterSpec('kernel', 'Kernel', 'choice', 'rbf',
                      'Linear uses a straight boundary; RBF can describe curved boundaries.',
                      choices=('linear', 'rbf')),
        ParameterSpec('gamma', 'RBF coefficient', 'choice', 'scale',
                      'Scale accounts for training-feature variance; auto uses 1 / number of features. '
                      'Ignored by the linear kernel.', choices=('scale', 'auto')),
    )),
)


def get_algorithm(name: str) -> AlgorithmSpec:
    for spec in ALGORITHMS:
        if spec.name == name:
            return spec
    raise UnknownAlgorithmError(f'Unknown classification algorithm {name!r}.')


def validate_parameters(name: str, values) -> dict[str, int | float | str]:
    spec = get_algorithm(name)
    if not isinstance(values, dict):
        from collections.abc import Mapping
        if not isinstance(values, Mapping):
            raise InvalidClassificationError('Algorithm parameters must be an object.')
    allowed = {parameter.name for parameter in spec.parameters}
    if set(values) - allowed:
        raise InvalidClassificationError('Unknown algorithm parameter(s): '
                                         + ', '.join(sorted(str(key) for key in set(values) - allowed)) + '.')
    result = {}
    for parameter in spec.parameters:
        value = values.get(parameter.name, parameter.default)
        if parameter.type == 'choice':
            if not isinstance(value, str) or value not in parameter.choices:
                raise InvalidClassificationError(f'{parameter.name} must be one of '
                                                 + ', '.join(parameter.choices) + '.')
        else:
            # Python integers are finite without converting them to a bounded float.
            if (isinstance(value, bool) or not isinstance(value, Real)
                    or (not isinstance(value, int) and not isfinite(value))):
                raise InvalidClassificationError(f'{parameter.name} must be a finite number.')
            if parameter.type == 'integer' and (not isinstance(value, int)):
                raise InvalidClassificationError(f'{parameter.name} must be an integer.')
            if value < parameter.minimum or value > parameter.maximum:
                raise InvalidClassificationError(f'{parameter.name} must be between '
                                                 f'{parameter.minimum} and {parameter.maximum}.')
        result[parameter.name] = value
    return result


def create_estimator(name: str, parameters: dict, *, random_state: int):
    values = validate_parameters(name, parameters)
    if name == 'baseline':
        return DummyClassifier(strategy='most_frequent')
    if name == 'knn':
        return KNeighborsClassifier(n_neighbors=values['k'], weights=values['weights'],
                                    metric=values['metric'])
    return SVC(C=values['C'], kernel=values['kernel'], gamma=values['gamma'], random_state=random_state)
