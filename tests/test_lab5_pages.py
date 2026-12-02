"""Lab 5 shells and assets must work without opening a database session."""
import pytest


@pytest.mark.parametrize(('path', 'root_id', 'module', 'table_id'), [
    ('/analysis', 'analysis-app', 'analysis-page', 'relationship-statistics'),
    ('/classification', 'classification-app', 'classification-page', 'classification-metrics'),
])
def test_analysis_shell_has_local_plotly_forms_and_accessible_tables(client, path, root_id, module, table_id):
    response = client.get(path)
    assert response.status_code == 200
    assert f'id="{root_id}"' in response.text and f'id="{table_id}"' in response.text
    assert f'{module}.js' in response.text and '/assets/plotly.js' in response.text
    assert 'role="status"' in response.text and '<noscript>' in response.text
    assert 'lab5.css' in response.text
    assert path not in client.get('/api/openapi.json').json()['paths']


@pytest.mark.parametrize('name', [
    'analysis-model', 'analysis-view', 'analysis-page',
    'classification-model', 'classification-view', 'classification-page',
])
def test_lab5_modules_are_served_without_database_access(client, name):
    response = client.get(f'/static/js/{name}.js')
    assert response.status_code == 200
    assert 'javascript' in response.headers['content-type']


def test_lab5_css_can_load_without_database(client):
    response = client.get('/static/lab5.css')
    assert response.status_code == 200
    assert 'text/css' in response.headers['content-type']


def test_plotly_is_served_locally_and_matches_the_python_figure_library(client):
    from plotly.offline import get_plotlyjs_version
    response = client.get('/assets/plotly.js')
    assert response.status_code == 200
    assert 'application/javascript' in response.headers['content-type']
    assert f'plotly.js v{get_plotlyjs_version()}' in response.text[:150]
    assert '/assets/plotly.js' not in client.get('/api/openapi.json').json()['paths']
