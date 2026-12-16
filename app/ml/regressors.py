"""Regressors for one-year forecasts. Each input starts with the most recent rate."""
from dataclasses import dataclass
from sklearn.base import BaseEstimator, RegressorMixin
from sklearn.ensemble import RandomForestRegressor
import numpy as np
from app.errors import UnknownAlgorithmError
from app.ml.algorithms import parse_parameters
from app.ml.domain import AlgorithmSpec, ParameterSpec


FOREST_RANDOM_SEED = 42
PREVIOUS_YEAR_COLUMN = 0


class LastValueRegressor(RegressorMixin, BaseEstimator):
    """Use scikit-learn's X (input features) and y (targets) interface without learning weights."""

    def fit(self, X, y):
        return self

    def predict(self, X):
        previous_years = np.asarray(X, dtype=float)
        return previous_years[:, PREVIOUS_YEAR_COLUMN]


@dataclass(frozen=True)
class RegressorSpec(AlgorithmSpec):
    explainable: bool = False


REGRESSORS = (
    RegressorSpec('naive', 'Last value (naive)', 'Carry the previous year’s value forward.'),
    RegressorSpec('forest', 'Random forest', 'Average predictions from trees trained on samples of past years.', (
        ParameterSpec('n_estimators', 'Trees', 'integer', 300,
                      'More trees stabilise the average but take longer.', 10, 1000),
        ParameterSpec('max_depth', 'Maximum depth', 'integer', 0,
                      '0 allows unlimited depth. Deep trees can overfit.', 0, 30),
        ParameterSpec('min_samples_leaf', 'Rows per leaf', 'integer', 5,
                      'Larger leaves average more cases and smooth the forecast.', 1, 50),
    ), explainable=True),
)


def get_regressor(name):
    for spec in REGRESSORS:
        if spec.name == name:
            return spec
    raise UnknownAlgorithmError(f'Unknown regressor {name!r}.')


def regressor_settings(name, parameters):
    return parse_parameters(get_regressor(name), parameters)


def make_regressor(name, parameters):
    settings = regressor_settings(name, parameters)
    if name == 'naive':
        return LastValueRegressor()
    # The form uses zero for unlimited depth. Scikit-learn uses None.
    if settings['max_depth'] == 0:
        settings['max_depth'] = None
    return RandomForestRegressor(random_state=FOREST_RANDOM_SEED, **settings)
