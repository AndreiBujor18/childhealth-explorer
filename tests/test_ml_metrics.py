"""Known confusion counts catch swapped axes and misleading zero-denominator scores."""
import pytest
import json
import numpy as np
from app.errors import InvalidQueryError
from app.ml.metrics import binary_metrics


def test_known_binary_metrics_and_fixed_negative_positive_axis_order():
    actual_labels = [0] * 5 + [1] * 5
    predicted_labels = [0, 0, 0, 1, 1, 0, 1, 1, 1, 1]
    matrix, metrics = binary_metrics(actual_labels, predicted_labels)
    assert matrix == ((3, 2), (1, 4))
    assert metrics.sensitivity == 4 / 5
    assert metrics.specificity == 3 / 5
    assert metrics.precision == 4 / 6
    assert metrics.negative_predictive_value == 3 / 4
    assert metrics.accuracy == 7 / 10


def test_majority_baseline_has_undefined_precision_rather_than_false_zero():
    matrix, metrics = binary_metrics([0, 0, 1, 1], [0, 0, 0, 0])
    assert matrix == ((2, 0), (2, 0))
    assert metrics.precision is None
    assert metrics.sensitivity == 0
    assert metrics.specificity == 1
    assert metrics.negative_predictive_value == 0.5


def test_absent_class_and_empty_labels_preserve_2_by_2_shape():
    matrix, metrics = binary_metrics([1, 1], [1, 1])
    assert matrix == ((0, 0), (0, 2))
    assert metrics.specificity is None and metrics.negative_predictive_value is None
    matrix, metrics = binary_metrics([], [])
    assert matrix == ((0, 0), (0, 0))
    assert metrics.accuracy is None


def test_numpy_predictions_produce_plain_json_serialisable_counts():
    matrix, metrics = binary_metrics(np.array([0, 1]), np.array([0, 1]))
    assert json.loads(json.dumps(matrix)) == [[1, 0], [0, 1]]
    assert type(matrix[0][0]) is int and type(metrics.accuracy) is float


@pytest.mark.parametrize('actual,predicted', [([0], []), ([2], [1]), ([1], [-1])])
def test_incompatible_labels_fail_clearly(actual, predicted):
    with pytest.raises(InvalidQueryError):
        binary_metrics(actual, predicted)
