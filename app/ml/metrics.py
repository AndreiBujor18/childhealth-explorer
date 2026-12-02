"""Binary metrics with fixed [negative, positive] ordering and undefined denominators."""
from app.ml.algorithms import InvalidClassificationError
from app.ml.domain import ClassificationMetrics


def binary_metrics(actual, predicted):
    actual, predicted = tuple(actual), tuple(predicted)
    if len(actual) != len(predicted):
        raise InvalidClassificationError('Actual and predicted labels must have the same length.')
    if any(value not in (0, 1) for value in (*actual, *predicted)):
        raise InvalidClassificationError('Classification labels must be 0 or 1.')
    tn = int(sum(a == 0 and p == 0 for a, p in zip(actual, predicted)))
    fp = int(sum(a == 0 and p == 1 for a, p in zip(actual, predicted)))
    fn = int(sum(a == 1 and p == 0 for a, p in zip(actual, predicted)))
    tp = int(sum(a == 1 and p == 1 for a, p in zip(actual, predicted)))

    def divide(numerator, denominator):
        return numerator / denominator if denominator else None

    metrics = ClassificationMetrics(divide(tp, tp + fn), divide(tn, tn + fp),
                                    divide(tp, tp + fp), divide(tn, tn + fn),
                                    divide(tp + tn, len(actual)))
    return ((tn, fp), (fn, tp)), metrics
