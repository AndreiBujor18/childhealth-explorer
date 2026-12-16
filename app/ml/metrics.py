"""Binary and continuous scores. Undefined ratios are reported as None."""
from collections import Counter
from dataclasses import dataclass

from sklearn.metrics import mean_absolute_error, root_mean_squared_error, r2_score

from app.errors import InvalidQueryError
from app.ml.domain import ClassificationMetrics


@dataclass(frozen=True)
class RegressionMetrics:
    mae: float
    rmse: float
    r2: float | None


def regression_metrics(actual, predicted) -> RegressionMetrics:
    # R² needs variation in the observed values.
    has_variation = len(set(actual)) > 1
    return RegressionMetrics(
        mae=float(mean_absolute_error(actual, predicted)),
        rmse=float(root_mean_squared_error(actual, predicted)),
        r2=float(r2_score(actual, predicted)) if has_variation else None,
    )


def _ratio(numerator: int, denominator: int) -> float | None:
    return numerator / denominator if denominator else None


def binary_metrics(actual, predicted):
    actual_labels = tuple(actual)
    predicted_labels = tuple(predicted)
    if len(actual_labels) != len(predicted_labels):
        raise InvalidQueryError('Actual and predicted labels must have the same length.')
    if any(label not in (0, 1) for label in (*actual_labels, *predicted_labels)):
        raise InvalidQueryError('Classification labels must be 0 or 1.')

    # Each key is (actual class, predicted class). Missing pairs have count zero.
    pair_counts = Counter(zip(actual_labels, predicted_labels, strict=True))
    true_negatives = pair_counts[0, 0]
    false_positives = pair_counts[0, 1]
    false_negatives = pair_counts[1, 0]
    true_positives = pair_counts[1, 1]

    confusion_matrix = (
        (true_negatives, false_positives),
        (false_negatives, true_positives),
    )
    metrics = ClassificationMetrics(
        sensitivity=_ratio(true_positives, true_positives + false_negatives),
        specificity=_ratio(true_negatives, true_negatives + false_positives),
        precision=_ratio(true_positives, true_positives + false_positives),
        negative_predictive_value=_ratio(true_negatives, true_negatives + false_negatives),
        accuracy=_ratio(true_positives + true_negatives, len(actual_labels)),
    )
    return confusion_matrix, metrics
