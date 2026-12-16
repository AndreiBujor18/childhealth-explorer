"""A new PostgreSQL schema can be initialised twice without loading pilot data."""
from uuid import uuid4
from sqlalchemy import inspect, text
from app import create_tables


def test_create_tables_in_empty_schema(repository_session, monkeypatch):
    connection = repository_session.connection()
    schema = 'bootstrap_' + uuid4().hex
    connection.execute(text(f'CREATE SCHEMA {schema}'))
    connection.execute(text(f'SET LOCAL search_path TO {schema}'))
    monkeypatch.setattr(create_tables, 'get_engine', lambda: connection)
    create_tables.main()
    create_tables.main()
    db = inspect(connection)
    assert set(db.get_table_names(schema=schema)) == {'source', 'indicator', 'country', 'observation', 'import_log'}
    assert connection.scalar(text('SELECT count(*) FROM observation')) == 0
    assert any(key['column_names'] == ['country_iso3', 'indicator_id', 'year', 'sex']
               for key in db.get_unique_constraints('observation', schema=schema))
