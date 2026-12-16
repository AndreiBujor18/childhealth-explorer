import pytest
from app.errors import InvalidQueryError, UnknownIndicatorError
from app.ml.forecast import ForecastQuery
from app.services.forecast_service import ForecastService
from tests.synthetic_years import AnnualData


def test_time_boundary_calendar_gaps_and_paired_rows(monkeypatch):
    training_examples_by_fit = []

    class Recorder:
        def fit(self, features, targets):
            training_examples_by_fit.append(dict(zip(targets, features.tolist(), strict=True)))
            return self

        def predict(self, features):
            return features[:, 0] + 1

    monkeypatch.setattr('app.services.forecast_service.make_regressor', lambda *_: Recorder())
    data = AnnualData()
    data.rows.reverse()
    result = ForecastService(data).evaluate(ForecastQuery('forest'))
    evaluation_fit, final_fit = training_examples_by_fit
    romania_targets = set(range(13, 23))
    # The 2016 gap also removes the next three targets from the French series.
    france_targets = set(range(113, 123)) - {116, 117, 118, 119}
    assert set(evaluation_fit) == romania_targets | france_targets
    for target, previous_values in evaluation_fit.items():
        assert previous_values == [target - 1, target - 2, target - 3]
    assert set(final_fit) == set(evaluation_fit) | {23, 123}
    assert result.test_year == 2023 and result.next_year == 2024
    assert result.predicted == 24 and result.naive == 23
    assert result.metrics.mae == 0 and result.baseline.mae == 1
    assert {(row.actual, row.predicted, row.naive) for row in result.predictions} == {(23, 23, 22), (123, 123, 122)}


def test_incomplete_country_dropped_from_both_scores():
    data = AnnualData()
    data.rows = [row for row in data.rows if row.value != 122]
    result = ForecastService(data).evaluate(ForecastQuery('naive'))
    assert [row.country_iso3 for row in result.predictions] == ['ROU']
    assert result.metrics == result.baseline and result.metrics.r2 is None
    with pytest.raises(InvalidQueryError, match='consecutive'):
        ForecastService(data).evaluate(ForecastQuery('naive', 'FRA'))


@pytest.mark.parametrize('changes', [dict(lags=0), dict(lags=6), dict(lags=True), dict(country_iso3='XXX')])
def test_bad_request(changes):
    with pytest.raises(InvalidQueryError):
        ForecastService(AnnualData()).evaluate(ForecastQuery('forest', **changes))


def test_short_series_and_unknown_indicator():
    service = ForecastService(AnnualData(2020))
    with pytest.raises(InvalidQueryError, match='training'):
        service.evaluate(ForecastQuery('naive'))
    with pytest.raises(UnknownIndicatorError):
        service.evaluate(ForecastQuery('naive', indicator_code='UNKNOWN'))


def test_explanation_reconstructs_final_forecast_and_uses_a_bounded_sample():
    from app.analysis_domain import YearValue
    data = AnnualData()
    for country_index in range(10):
        for year in range(2000, 2024):
            value = (country_index + 1) * 10 + year - 2000
            data.rows.append(YearValue(f'C{country_index}', 'Synthetic', year, value))
    service = ForecastService(data)
    result = service.evaluate(ForecastQuery('forest', lags=3, explain=True,
                                            parameters={'n_estimators': 20, 'min_samples_leaf': 1}))
    explanation = result.explanation
    assert explanation.sample_count == 100
    assert [item.value for item in explanation.effects] == [23, 22, 21]
    assert all(item.importance >= 0 for item in explanation.effects)
    reconstructed_forecast = explanation.base_value + sum(effect.contribution for effect in explanation.effects)
    assert reconstructed_forecast == pytest.approx(result.predicted, abs=1e-4)


def test_explanation_only_on_request_and_only_for_trees():
    service = ForecastService(AnnualData())
    with pytest.raises(InvalidQueryError, match='SHAP'):
        service.evaluate(ForecastQuery('naive', explain=True))
    assert service.evaluate(ForecastQuery('forest', parameters={'n_estimators': 10})).explanation is None


def test_last_year_dominates_on_a_synthetic_first_order_process():
    import numpy as np
    from app.analysis_domain import YearValue
    rng = np.random.default_rng(42)
    data = AnnualData()
    data.rows.clear()
    for country_index in range(60):
        value = 50
        code = 'ROU' if country_index == 0 else f'C{country_index}'
        for year in range(1995, 2024):
            value = 10 + 0.8 * value + rng.uniform(-5, 5)
            data.rows.append(YearValue(code, 'Synthetic', year, value))
    report = ForecastService(data).evaluate(ForecastQuery('forest', explain=True, parameters={'n_estimators': 20}))
    assert max(report.explanation.effects, key=lambda effect: effect.importance).lag == 1
