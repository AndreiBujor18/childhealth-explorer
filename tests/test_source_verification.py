"""Exercise the feasibility report and HTTP cache entirely offline."""
import csv
import hashlib
import json
import sys
import pytest
import requests
from etl import verify_sources
from etl.http_client import JsonClient


def response(url, payload, status=200):
    result = requests.Response()
    result.url = url
    result.status_code = status
    result._content = json.dumps(payload).encode()
    return result


def test_cache_refresh_separates_queries_and_preserves_audit(tmp_path, monkeypatch):
    client = JsonClient(tmp_path)
    urls = []

    def fetch(url, timeout):
        urls.append(url)
        return response(url, {'version': len(urls)})

    monkeypatch.setattr(client.session, 'get', fetch)
    url = 'https://example.org/countries'
    assert client.get(url, {'page': 1}) == client.get(url, {'page': 1}) == {'version': 1}
    assert client.get(url, {'page': 2}) == {'version': 2}
    client.refresh = True
    assert client.get(url, {'page': 1}) == {'version': 3}
    assert urls == [url + '?page=1', url + '?page=2', url + '?page=1']
    assert [call['cached'] for call in client.calls] == [False, True, False, False]
    last = client.calls[-1]
    content = (tmp_path / last['cache_file']).read_bytes()
    assert last['sha256'] == hashlib.sha256(content).hexdigest()
    assert last['bytes'] == len(content)
    monkeypatch.setattr(client.session, 'get', lambda url, timeout: response(url, {}, 503))
    with pytest.raises(requests.HTTPError):
        client.get(url, {'page': 1})
    client.refresh = False
    assert client.get(url, {'page': 1}) == {'version': 3}


@pytest.fixture
def study(tmp_path, monkeypatch):
    config = tmp_path / 'config'
    config.mkdir()
    (config / 'study.json').write_text(json.dumps(dict(pilot_countries=['ROU'], start_year=2022, end_year=2023)))
    (config / 'indicators.json').write_text(json.dumps([dict(source='worldbank', code=c) for c in ('A', 'B')]))
    monkeypatch.setattr(verify_sources, 'ROOT', tmp_path)
    monkeypatch.setattr(sys, 'argv', ['verify_sources', '--refresh'])
    monkeypatch.setattr(verify_sources, 'JsonClient', lambda refresh: JsonClient(tmp_path / 'cache', refresh))
    records = {'country': [dict(id='ROU', region={'id': 'ECS'})],
               'indicator/A': [{'id': 'A'}], 'indicator/B': [{'id': 'B'}],
               'country/ROU/indicator/A': [dict(countryiso3code='ROU', date='2023', value=6.9),
                                           dict(countryiso3code='ROU', date='2022', value=None)],
               'country/ROU/indicator/B': [dict(countryiso3code='ROU', date='2022', value=3)]}

    def fetch(self, url, timeout):
        path = url.split('/v2/')[1].split('?')[0]
        return response(url, [{'pages': 1}, records[path]])

    monkeypatch.setattr(requests.Session, 'get', fetch)
    return records, tmp_path / 'docs/evidence'


def test_report_distinguishes_non_null_coverage_from_common_years(study):
    _, out = study
    verify_sources.main()
    report = json.loads((out / 'api_validation.json').read_text())
    assert report['complete_country_years_all_indicators'] == 0
    assert report['complete_country_years_by_country'] == {'ROU': 0}
    assert report['indicators'][0]['romania_2023'] == '6.9'
    assert report['indicators'][0]['missing_country_years'] == 1
    assert report['indicators'][1]['official_metadata'] == [{'id': 'B'}]
    with (out / 'coverage.csv').open() as stream:
        assert [row['coverage_percent'] for row in csv.DictReader(stream)] == ['50.0', '50.0']
    with (out / 'sample_observations.csv').open() as stream:
        assert len(list(csv.DictReader(stream))) == 3


@pytest.mark.parametrize('path, message', [('country', 'aggregate'), ('country/ROU/indicator/B', 'No data')])
def test_bad_sources_never_publish_partial_evidence(study, path, message):
    records, out = study
    records[path] = []
    with pytest.raises(ValueError, match=message):
        verify_sources.main()
    assert not out.exists()
