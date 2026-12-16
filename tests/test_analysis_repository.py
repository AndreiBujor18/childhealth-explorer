"""Real PostgreSQL country aggregation in an isolated rolled-back schema."""
from decimal import Decimal
from app.models import Country, Indicator, Observation, Source
from app.repositories.analysis_repository import AnalysisRepository


def test_available_years_btsx_boundaries_nulls_and_country_without_region(repository_session):
    repository_session.add(Country(iso3='ZZZ', name='Country without region', region=None))
    repository_session.add_all([
        Observation(country_iso3='ROU', indicator_id=1, year=2020, sex='BTSX', value=Decimal('9.1')),
        Observation(country_iso3='ROU', indicator_id=1, year=2021, sex='BTSX', value=None),
        Observation(country_iso3='ZZZ', indicator_id=1, year=2023, sex='BTSX', value=None),
    ])
    repository_session.flush()
    repository = AnalysisRepository(repository_session)
    means = repository.country_means(('MORT',), 2020, 2023)
    means_by_country = {row.country_iso3: row for row in means}
    assert means_by_country['ROU'].mean == 8
    assert means_by_country['ROU'].available_years == 2
    assert means_by_country['ZZZ'].region is None
    assert means_by_country['ZZZ'].mean is None and means_by_country['ZZZ'].available_years == 0
    assert repository.find_indicator('MORT').code == 'MORT'
    assert repository.find_indicator('UNKNOWN') is None
    assert repository.country_means((), 2000, 2023) == ()


def test_default_mortality_is_source_specific(repository_session):
    repository_session.add(Source(source_id=2, name='alternative provider'))
    repository_session.add_all([
        Indicator(indicator_id=3, code='SH.DYN.MORT', concept_code='mortality', name='WB target', source_id=1),
        Indicator(indicator_id=4, code='SH.DYN.MORT', concept_code='mortality', name='Other target', source_id=2),
    ])
    repository_session.flush()
    repository_session.add_all([
        Observation(country_iso3='ROU', indicator_id=3, year=2023, sex='BTSX', value=Decimal('7')),
        Observation(country_iso3='ROU', indicator_id=4, year=2023, sex='BTSX', value=Decimal('100')),
    ])
    repository_session.flush()
    repository = AnalysisRepository(repository_session)
    assert repository.find_indicator('SH.DYN.MORT').name == 'WB target'
    rows = repository.country_means(('SH.DYN.MORT',), 2023, 2023)
    assert len(rows) == 1 and rows[0].mean == 7
    assert [row.value for row in repository.all_yearly_values('SH.DYN.MORT')] == [7]


def test_yearly_series_preserves_gaps_flags_and_country_boundaries(repository_session):
    repository_session.add_all([
        Observation(country_iso3='ROU', indicator_id=1, year=2020, sex='BTSX',
                    value=Decimal('9.5'), is_outlier=True),
        Observation(country_iso3='ROU', indicator_id=1, year=2021, sex='BTSX', value=None),
    ])
    repository_session.flush()
    repository = AnalysisRepository(repository_session)
    rows = repository.all_yearly_values('MORT')
    assert [(row.country_iso3, row.year, row.value) for row in rows] == [
        ('FRA', 2020, 4), ('KEN', 2023, 40), ('ROU', 2020, 9.5),
        ('ROU', 2023, 6.9), ('USA', 2023, 6.5)]
    assert repository.all_yearly_values('UNKNOWN') == ()
