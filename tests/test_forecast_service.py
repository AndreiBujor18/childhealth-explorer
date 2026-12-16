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
