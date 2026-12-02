"""Statistical HTTP contract and server-built Plotly figures, without a database."""
from dataclasses import replace
from statistics import median

import pytest

from app.analysis_domain import CountryMean
from app.dependencies import get_analysis_service
from app.services.analysis_service import AnalysisService
from tests.test_analysis_service import FakeAnalysisRepository, GDP, known_rows, mean


URL = '/api/analysis/relationship'
X = 'IM_MCV1'
Y = 'SH.DYN.MORT'


def rows_for_defaults():
    codes = {'X': X, 'Y': Y}
    rows = [replace(row, indicator_code=codes[row.indicator_code],
                    available_years=5 - int(row.country_iso3[1:])) for row in known_rows()]
    rows.extend(mean(index, GDP, value)
                for index, value in enumerate((1000, 10000, 100, 100000, 1000)))
    # This country has a pair, but lacks GDP: excluded only when adjusting.
    rows.extend((mean(5, X, 10), mean(5, Y, 11)))
    return rows


class CapturingService:
    def __init__(self, rows=None):
        self.queries = []
        self.repository = FakeAnalysisRepository(rows_for_defaults() if rows is None else rows,
                                                 indicators=(X, Y, GDP))
        self.service = AnalysisService(self.repository)

    def relationship(self, query):
        self.queries.append(query)
        return self.service.relationship(query)


def use_service(client, rows=None):
    service = CapturingService(rows)
    client.app.dependency_overrides[get_analysis_service] = lambda: service
    return service


def test_default_request_exposes_typed_statistics_coverage_and_exclusions(client):
    service = use_service(client)
    response = client.get(URL)
    assert response.status_code == 200
    data = response.json()
    assert data['query'] == {'x_code': X, 'y_code': Y, 'first_year': 2015, 'last_year': 2019,
                             'control_code': GDP}
    assert service.repository.calls == [((X, Y, GDP), 2015, 2019)]
    assert data['sample_size'] == len(data['points']) == 5
    assert data['log10_codes'] == [GDP]
    assert [point['x_available_years'] for point in data['points']] == [5, 4, 3, 2, 1]
    assert [point['control_available_years'] for point in data['points']] == [5] * 5
    assert data['excluded'] == [{'country_iso3': 'C05', 'country_name': 'Country 05',
                                 'reason': f'Missing {GDP} mean.'}]
    for correlation in ('pearson', 'spearman'):
        assert isinstance(data[correlation]['value'], float)
        assert 0 <= data[correlation]['p_value'] <= 1
    for name in ('simple_regression', 'adjusted_regression'):
        fit = data[name]
        assert all(isinstance(fit[key], float) for key in (
            'intercept', 'slope', 'ci_low', 'ci_high', 'p_value', 'r_squared'))
        assert fit['ci_low'] <= fit['slope'] <= fit['ci_high']
    assert data['simple_regression']['slope'] == pytest.approx(2)


def test_plotly_figure_contains_axes_country_markers_and_adjusted_line_at_median_control(client):
    use_service(client)
    response = client.get(URL)
    assert response.status_code == 200
    data = response.json()
    figure = data['figure']
    assert set(figure) == {'data', 'layout'}
    markers, simple, adjusted = figure['data']
    assert markers['type'] == 'scatter' and markers['mode'] == 'markers'
    assert markers['text'] == [point['country_name'] for point in data['points']]
    assert markers['x'] == [point['x'] for point in data['points']]
    assert markers['y'] == [point['y'] for point in data['points']]
    assert figure['layout']['xaxis']['title']['text'] == f'Indicator {X} (unit)'
    assert figure['layout']['yaxis']['title']['text'] == f'Indicator {Y} (unit)'
    assert simple['mode'] == adjusted['mode'] == 'lines'
    assert simple['x'] == sorted(point['x'] for point in data['points'])
    fit = data['adjusted_regression']
    held_control = median(point['control'] for point in data['points'])
    expected = [fit['intercept'] + fit['slope'] * x + fit['control_coefficient'] * held_control
                for x in adjusted['x']]
    assert adjusted['y'] == pytest.approx(expected)
    assert 'control held at median' in adjusted['name']
    # A conditional line holds GDP fixed; it must not join each country's own adjusted prediction.
    assert adjusted['y'] != pytest.approx([point['fitted_adjusted'] for point in data['points']])


def test_blank_control_disables_adjustment_and_retains_countries_with_missing_gdp(client):
    service = use_service(client)
    response = client.get(URL, params={'control_code': ''})
    assert response.status_code == 200
    data = response.json()
    assert service.queries[-1].control_code is None
    assert data['query']['control_code'] is None
    assert data['control_indicator'] is None and data['adjusted_regression'] is None
    assert data['sample_size'] == 6 and data['excluded'] == []
    assert data['log10_codes'] == []
    assert len(data['figure']['data']) == 2
    assert all(point['control'] is None and point['fitted_adjusted'] is None for point in data['points'])


def test_gdp_axis_is_explicitly_labelled_log10(client):
    use_service(client)
    response = client.get(URL, params={'x_code': GDP, 'control_code': ''})
    assert response.status_code == 200
    data = response.json()
    assert data['figure']['layout']['xaxis']['title']['text'] == f'log10 Indicator {GDP} (unit)'
    assert data['log10_codes'] == [GDP]
    assert [point['x'] for point in data['points']] == pytest.approx([3, 4, 2, 5, 3])


@pytest.mark.parametrize('params', [{'x_code': 'UNKNOWN'}, {'y_code': 'UNKNOWN'},
                                    {'control_code': 'UNKNOWN'}])
def test_unknown_indicators_are_json_404_errors(client, params):
    use_service(client)
    response = client.get(URL, params=params)
    assert response.status_code == 404
    assert response.headers['content-type'].startswith('application/json')
    assert 'Unknown indicator' in response.json()['detail']


@pytest.mark.parametrize('params', [{'first_year': 2020, 'last_year': 2019}, {'x_code': Y},
                                    {'control_code': X}])
def test_invalid_semantic_queries_are_json_422_errors(client, params):
    use_service(client)
    response = client.get(URL, params=params)
    assert response.status_code == 422 and isinstance(response.json()['detail'], str)


@pytest.mark.parametrize('params', [{'first_year': 'abc'}, {'last_year': '2019.5'},
                                    {'first_year': 1899}, {'last_year': 2101}])
def test_malformed_years_are_rejected_before_service_method(client, params):
    service = use_service(client)
    response = client.get(URL, params=params)
    assert response.status_code == 422 and isinstance(response.json()['detail'], list)
    assert service.queries == []


def test_constant_indicator_is_a_controlled_422_instead_of_nan_or_server_error(client):
    rows = [replace(row, mean=50) if row.indicator_code == X else row for row in rows_for_defaults()]
    use_service(client, rows)
    response = client.get(URL)
    assert response.status_code == 422
    assert 'must vary' in response.json()['detail']


def test_insufficient_complete_countries_is_a_json_422(client):
    rows = [row for row in rows_for_defaults() if row.country_iso3 in ('C00', 'C01', 'C02')]
    use_service(client, rows)
    response = client.get(URL)
    assert response.status_code == 422
    assert 'At least 4 countries with complete data' in response.json()['detail']


def test_null_mean_stays_an_explicit_exclusion_in_response(client):
    rows = rows_for_defaults() + [CountryMean('C06', 'Country 06', None, X, None, 0),
                                  CountryMean('C06', 'Country 06', None, Y, 3.0, 1),
                                  CountryMean('C06', 'Country 06', None, GDP, 1000.0, 1)]
    use_service(client, rows)
    response = client.get(URL)
    assert response.status_code == 200
    assert response.json()['excluded'][-1] == {'country_iso3': 'C06', 'country_name': 'Country 06',
                                              'reason': f'Missing {X} mean.'}
