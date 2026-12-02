"""Real PostgreSQL country aggregation in an isolated rolled-back schema."""
from decimal import Decimal
from app.models import Country, Indicator, Observation, Source
from app.repositories.analysis_repository import AnalysisRepository


def test_available_years_btsx_boundaries_nulls_and_country_without_region(repository_session):
    s = repository_session
    s.add(Country(iso3='ZZZ', name='Country without region', region=None))
    s.add_all([
        Observation(country_iso3='ROU', indicator_id=1, year=2020, sex='BTSX', value=Decimal('9.1')),
        Observation(country_iso3='ROU', indicator_id=1, year=2021, sex='BTSX', value=None),
        Observation(country_iso3='ZZZ', indicator_id=1, year=2023, sex='BTSX', value=None),
    ])
    s.flush()
    repository = AnalysisRepository(s)
    rows = {r.country_iso3: r for r in repository.country_means(('MORT',), 2020, 2023)}
    assert rows['ROU'].mean == 8
    assert rows['ROU'].available_years == 2
    assert rows['ZZZ'].region is None
    assert rows['ZZZ'].mean is None and rows['ZZZ'].available_years == 0
    assert repository.find_indicator('MORT').code == 'MORT'
    assert repository.find_indicator('UNKNOWN') is None
    assert repository.country_means((), 2000, 2023) == ()


def test_default_mortality_is_source_specific(repository_session):
    s = repository_session
    s.add(Source(source_id=2, name='alternative provider'))
    s.add_all([
        Indicator(indicator_id=3, code='SH.DYN.MORT', concept_code='mortality', name='WB target', source_id=1),
        Indicator(indicator_id=4, code='SH.DYN.MORT', concept_code='mortality', name='Other target', source_id=2),
    ])
    s.flush()
    s.add_all([
        Observation(country_iso3='ROU', indicator_id=3, year=2023, sex='BTSX', value=Decimal('7')),
        Observation(country_iso3='ROU', indicator_id=4, year=2023, sex='BTSX', value=Decimal('100')),
    ])
    s.flush()
    repo = AnalysisRepository(s)
    assert repo.find_indicator('SH.DYN.MORT').name == 'WB target'
    rows = repo.country_means(('SH.DYN.MORT',), 2023, 2023)
    assert len(rows) == 1 and rows[0].mean == 7
