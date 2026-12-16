import pytest
from app.dependencies import get_forecast_service
from app.services.forecast_service import ForecastService
from tests.synthetic_years import AnnualData

URL = '/api/ml/forecast/evaluations'


@pytest.fixture
def api(client):
    client.app.dependency_overrides[get_forecast_service] = lambda: ForecastService(AnnualData())
    return client


def test_regressor_options_and_openapi_without_database(client):
    regressors = client.get('/api/ml/regressors').json()
    assert [model['name'] for model in regressors] == ['naive', 'forest']
    assert [model['explainable'] for model in regressors] == [False, True]
    forest_parameters = regressors[1]['parameters']
    assert [parameter['default'] for parameter in forest_parameters] == [300, 0, 5]
    assert URL in client.get('/api/openapi.json').json()['paths']


def test_country_forecast_and_plot_gap(api):
    response = api.post(URL, json={'algorithm': 'naive', 'country_iso3': 'FRA'})
    assert response.status_code == 200
    data = response.json()
    assert data['country_name'] == 'France'
    assert data['explanation'] is None
    assert data['waterfall_figure'] is None
    assert data['importance_figure'] is None
    assert data['metrics'] == data['baseline']
    assert data['metrics']['mae'] == 1
    assert len(data['predictions']) == 2
    observed, forecast = data['figure']['data']
    missing_year_index = observed['x'].index(2016)
    assert observed['y'][missing_year_index] is None
    assert forecast['x'] == [2023, 2024]
    assert forecast['y'][-1] == data['predicted'] == 123


@pytest.mark.parametrize('body, status', [
    ({'algorithm': 'other'}, 404), ({'indicator_code': 'unknown'}, 404),
    ({'country_iso3': 'ZZZ'}, 422), ({'lags': 6}, 422), ({'lags': True}, 422),
    ({'parameters': {'n_estimators': 9}}, 422), ({'parameters': {'max_depth': 10**400}}, 422),
    ({'unexpected': 1}, 422),
    ({'algorithm': 'naive', 'explain': True}, 422), ({'explain': 'yes'}, 422),
])
def test_forecast_errors_are_json(api, body, status):
    response = api.post(URL, json={'algorithm': 'forest', **body})
    assert response.status_code == status and response.json()['detail']


def test_invalid_text_is_rejected_before_indicator_lookup(client):
    class NoLookup:
        def find_indicator(self, code):
            pytest.fail('A NUL byte cannot be sent to a PostgreSQL text column')

    client.app.dependency_overrides[get_forecast_service] = lambda: ForecastService(NoLookup())
    response = client.post(URL, json={'algorithm': 'naive', 'indicator_code': 'SH.DYN.MORT\x00'})
    assert response.status_code == 422
    assert response.json()['detail'][0]['loc'] == ['body', 'indicator_code']


def test_explanation_figures_match_the_selected_country_and_final_fit(api):
    response = api.post(URL, json={'algorithm': 'forest', 'parameters': {'n_estimators': 15}, 'explain': True})
    assert response.status_code == 200
    result = response.json()
    waterfall = result['waterfall_figure']['data'][0]
    assert waterfall['x'] == ['Base', '2023', '2022', '2021', 'Forecast']
    assert waterfall['measure'] == ['absolute', 'relative', 'relative', 'relative', 'total']
    assert sum(waterfall['y']) == pytest.approx(result['predicted'])
    importance = result['importance_figure']['data'][0]
    assert importance['x'] == [effect['importance'] for effect in result['explanation']['effects']]
