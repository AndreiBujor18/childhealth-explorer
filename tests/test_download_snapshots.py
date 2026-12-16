"""Exercise successful pagination and rejection before a snapshot is replaced."""
import json
from urllib.parse import parse_qs, urlsplit
import pytest
import requests
from etl.extract_owid import download_owid_for_year
from etl.extract_who import download_who_for_year
from etl.extract_worldbank import download_worldbank_countries
from etl.raw_files import json_pages, read_snapshot


@pytest.fixture
def offline(monkeypatch):
    replies, calls = [], []

    def fetch(self, url, params=None, timeout=None):
        response = requests.Response()
        response.url = requests.Request('GET', url, params=params).prepare().url
        calls.append(response.url)
        response.status_code = 200
        body = replies.pop(0)
        response._content = body if isinstance(body, bytes) else json.dumps(body).encode()
        return response

    monkeypatch.setattr(requests.Session, 'get', fetch)
    return replies, calls


def test_worldbank_pages_keep_country_envelopes_and_request_history(tmp_path, offline):
    replies, calls = offline
    replies.extend([{'page': i, 'pages': 2}, [{'id': code}]] for i, code in enumerate(['ROU', 'FRA'], 1))
    path, _ = download_worldbank_countries(output_dir=tmp_path)
    assert [page[1][0]['id'] for page in json_pages(path)] == ['ROU', 'FRA']
    assert [parse_qs(urlsplit(url).query)['page'] for url in calls] == [['1'], ['2']]
    assert [r['url'] for r in read_snapshot(path)['requests']] == calls


def test_who_next_link_and_incomplete_refresh(tmp_path, offline):
    replies, calls = offline
    replies.extend([{'value': [{'id': 1}], '@odata.nextLink': '?page=2'}, {'value': [{'id': 2}]}])
    path, _ = download_who_for_year('M', ['ROU'], 2023, output_dir=tmp_path)
    assert len(json_pages(path)) == 2 and calls[1].endswith('?page=2')
    assert "TimeDim ge 2023" in parse_qs(urlsplit(calls[0]).query)['$filter'][0]
    before = path.read_bytes()
    replies.append({'value': [], '@odata.nextLink': 'https://other.example.org/'})
    with pytest.raises(ValueError, match='Unexpected pagination host'):
        download_who_for_year('M', ['ROU'], 2023, output_dir=tmp_path)
    assert path.read_bytes() == before and len(calls) == 3


def test_owid_rejects_malformed_rows_and_missing_metadata(tmp_path, offline):
    replies, _ = offline
    csv = b'Entity,Code,Year,Rate\nRomania,ROU,2023,0.69\n'
    replies.extend([csv, {'columns': {'Rate': {}}}, csv + b'France,FRA,2023\n', csv, {}])
    path, _ = download_owid_for_year('child-mortality', 2023, output_dir=tmp_path)
    assert path.read_bytes() == csv
    for message in ('malformed', 'metadata'):
        with pytest.raises(ValueError, match=message):
            download_owid_for_year('child-mortality', 2023, output_dir=tmp_path)
        assert path.read_bytes() == csv
        assert read_snapshot(path)['requests'][0]['url'].endswith('child-mortality.csv')
