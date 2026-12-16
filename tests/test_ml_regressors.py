import pytest
from app.errors import InvalidQueryError, UnknownAlgorithmError
from app.ml.metrics import regression_metrics
from app.ml.regressors import make_regressor, regressor_settings


def test_last_value_uses_only_the_previous_year():
    model = make_regressor('naive', {})
    model.fit([[11, 12]], [10])
    assert model.predict([[5, 6], [8, 9]]).tolist() == [5, 8]


def test_forest_defaults_and_overrides():
    model = make_regressor('forest', {'n_estimators': 15})
    assert model.n_estimators == 15 and model.max_depth is None and model.min_samples_leaf == 5
    assert make_regressor('forest', {'max_depth': 4}).max_depth == 4
    with pytest.raises(UnknownAlgorithmError):
        make_regressor('knn', {})


@pytest.mark.parametrize('name, settings', [('naive', {'max_depth': 2}), ('forest', {'max_depth': True}),
                                           ('forest', {'min_samples_leaf': 1.5}),
                                           ('forest', {'n_estimators': 10**400})])
def test_bad_configuration(name, settings):
    with pytest.raises(InvalidQueryError):
        regressor_settings(name, settings)


def test_errors_and_undefined_r_squared():
    scores = regression_metrics([1, 5], [1, 3])
    assert scores.mae == 1
    assert scores.rmse == pytest.approx(2**0.5)
    assert scores.r2 == 0.5
    assert regression_metrics([1], [4]).r2 is None
    assert regression_metrics([2, 2], [2, 3]).r2 is None
