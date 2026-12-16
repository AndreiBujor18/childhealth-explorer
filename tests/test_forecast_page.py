def test_forecast_shell_uses_local_assets_and_stays_out_of_openapi(client):
    page = client.get('/forecast')
    assert page.status_code == 200
    assert 'href="/forecast" aria-current="page"' in page.text
    for part in ('role="status"', 'id="scores"', 'id="trend"', 'name="lags"', '/assets/plotly.js',
                 'forecast-page.js', '<noscript>', 'name="explain"', 'id="explanation" hidden',
                 'id="waterfall"', 'id="importance"', 'id="effects"'):
        assert part in page.text
    assert '/forecast' not in client.get('/api/openapi.json').json()['paths']
    assert 'href="/forecast"' in client.get('/classification').text
    for module in ('forecast-page', 'forecast-model', 'forecast-view', 'parameters', 'dom'):
        assert client.get(f'/static/js/{module}.js').status_code == 200
