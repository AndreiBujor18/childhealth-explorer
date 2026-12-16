"""End-to-end import checks use temporary snapshots and a rolled-back PostgreSQL schema."""
import json
from unittest.mock import Mock
import pytest
from sqlalchemy import select, text
from sqlalchemy.orm import sessionmaker
from app.models import ImportLog, Observation, Indicator
from etl import import_all, import_owid, import_who, import_unicef, import_worldbank
from etl import import_runner, import_source, study
from etl.raw_files import save_snapshot
from etl.step_result import StepResult, StepStatus


def test_worldbank_import_and_failed_refresh_preserve_previous_observations(
        repository_session, tmp_path, monkeypatch):
    s = repository_session
    # The fixture inserts explicit primary keys. Start generated IDs after its seed rows.
    s.execute(text("SELECT setval(pg_get_serial_sequence('indicator', 'indicator_id'), max(indicator_id)) FROM indicator"))
    s.execute(text("SELECT setval(pg_get_serial_sequence('source', 'source_id'), max(source_id)) FROM source"))
    factory = sessionmaker(bind=s.get_bind(), join_transaction_mode='create_savepoint')
    monkeypatch.setattr(study, 'RAW', tmp_path)
    monkeypatch.setattr(import_runner, 'RAW', tmp_path)
    item = next(i for i in study.indicators('worldbank') if i['code'] == 'SH.DYN.MORT')
    monkeypatch.setattr(import_runner, 'indicators', lambda source: [item])

    def snapshot(path, rows):
        content = json.dumps({'responses': [[{'pages': 1}, rows]]}).encode()
        save_snapshot(path, content, [{'url': 'https://example.org/study'}])

    snapshot(tmp_path / 'worldbank/countries.json', [
        dict(id='ROU', iso2Code='RO', name='Romania', region=dict(id='ECS', value='Europe'),
             incomeLevel=dict(value='High'))])
    row = dict(countryiso3code='ROU', date='2023', value=6.9, indicator={'id': item['code']})
    path = study.raw_path(item)
    snapshot(path, [row, {**row, 'countryiso3code': 'WLD'}])
    first, = import_worldbank.import_all(factory)
    assert (first.new_rows, first.rejected_rows) == (1, 1)
    snapshot(path, [{**row, 'value': 7.1}])
    second, = import_worldbank.import_all(factory)
    assert (second.new_rows, second.updated_rows) == (0, 1)
    path.write_text('broken')
    failed, = import_worldbank.import_all(factory)
    assert not failed.succeeded and 'hash mismatch' in failed.message
    values = s.scalars(select(Observation.value).join(Indicator).where(Indicator.code == item['code'])).all()
    assert [float(v) for v in values] == [7.1]
    assert list(s.scalars(select(ImportLog.rows_loaded))) == [1, 1]


def test_empty_catalog_fails_before_reading_any_indicators(monkeypatch):
    from unittest.mock import MagicMock
    monkeypatch.setattr(import_runner.ImportRepository, 'list_valid_countries', lambda _: [])
    step, = import_who.import_all(MagicMock())
    assert step.item == 'countries' and not step.succeeded and 'empty' in step.message


@pytest.mark.parametrize('module, source', [(import_owid, 'owid'), (import_unicef, 'unicef')])
def test_command_forwards_injected_session_to_the_right_source(module, source, monkeypatch):
    factory = Mock()
    runner = Mock(return_value=import_runner.ImportRun({}, ()))
    monkeypatch.setattr(import_source, 'run_source_import', runner)
    module.import_all(factory)
    runner.assert_called_once_with(source, factory)


def test_cli_persists_failed_report_before_reporting_failure(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(import_source, 'ROOT', tmp_path)
    monkeypatch.setattr(import_source, 'get_session_factory', Mock())
    run = import_runner.ImportRun({'failed': ['M']}, (StepResult('who', 'M', StepStatus.FAILED, 'No file'),))
    monkeypatch.setattr(import_source, 'run_source_import', Mock(return_value=run))
    with pytest.raises(RuntimeError, match='Failed who indicators: M'):
        import_source.main('who')
    assert json.loads((tmp_path / '.local/imports/who-latest.json').read_text()) == run.report
    assert 'who/M: failed' in capsys.readouterr().out


def test_all_sources_requires_country_metadata_first(monkeypatch):
    calls = []
    monkeypatch.setattr(import_all, 'import_source', calls.append)
    import_all.main()
    assert calls[0] == 'worldbank' and set(calls[1:]) == {'unicef', 'owid', 'who'}
