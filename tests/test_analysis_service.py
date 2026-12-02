"""Known country-level associations and invalid samples; no database or network."""
from dataclasses import replace
from math import sqrt

import pytest

from app.analysis_domain import CountryMean, RelationshipQuery
from app.domain import IndicatorInfo
from app.errors import InvalidQueryError, UnknownIndicatorError
from app.services.analysis_service import AnalysisService


GDP = 'NY.GDP.PCAP.PP.KD'


class FakeAnalysisRepository:
    def __init__(self, rows=(), indicators=('X', 'Y', 'Z', GDP)):
        self.rows = tuple(rows)
        self.indicators = indicators
        self.calls = []

    def find_indicator(self, code):
        return IndicatorInfo(code, f'Indicator {code}', 'unit') if code in self.indicators else None

    def country_means(self, codes, first_year, last_year):
        self.calls.append((codes, first_year, last_year))
        return tuple(row for row in self.rows if row.indicator_code in codes)


def mean(index, code, value, *, years=5, region='Example region'):
    return CountryMean(f'C{index:02}', f'Country {index:02}', region, code, value, years)


def known_rows():
    # Noise sums to zero and is orthogonal to x: slope=2, intercept=3,
    # explained sum of squares=40 and residual sum of squares=14.
    rows = []
    for index, noise in enumerate((1, -2, 2, -2, 1)):
        rows.extend((mean(index, 'X', index), mean(index, 'Y', 3 + 2 * index + noise)))
    return rows


def query(**changes):
    return replace(RelationshipQuery('X', 'Y', control_code=None), **changes)


def test_correlations_regression_and_predictions_match_hand_calculated_sample():
    repository = FakeAnalysisRepository(reversed(known_rows()))
    report = AnalysisService(repository).relationship(query())
    assert repository.calls == [(('X', 'Y'), 2015, 2019)]
    assert report.sample_size == 5
    assert report.pearson.value == pytest.approx(sqrt(40 / 54))
    assert report.spearman.value == pytest.approx(0.8)
    fit = report.simple_regression
    assert fit.intercept == pytest.approx(3)
    assert fit.slope == pytest.approx(2)
    assert fit.r_squared == pytest.approx(40 / 54)
    assert fit.ci_low < 2 < fit.ci_high
    assert fit.ci_low == pytest.approx(2 - 3.182446305 * sqrt(14 / 30), abs=1e-8)
    assert fit.ci_high == pytest.approx(2 + 3.182446305 * sqrt(14 / 30), abs=1e-8)
    assert 0 < fit.p_value < 1
    assert [point.fitted for point in report.points] == pytest.approx([3, 5, 7, 9, 11])
    assert all(point.fitted_adjusted is None for point in report.points)
    assert report.adjusted_regression is None
    assert report.log10_codes == ()


def test_control_removes_a_known_confounded_association():
    rows = []
    for index in range(30):
        z = index / 3
        rows.extend((mean(index, 'X', z + (index % 3) * 0.5),
                     mean(index, 'Y', 2 * z + ((index * 7) % 5) * 0.1),
                     mean(index, 'Z', z)))
    report = AnalysisService(FakeAnalysisRepository(rows)).relationship(query(control_code='Z'))
    assert report.simple_regression.slope > 1.5
    assert abs(report.adjusted_regression.slope) < 0.2
    assert report.adjusted_regression.control_coefficient == pytest.approx(2, abs=0.1)
    assert report.adjusted_regression.r_squared > report.simple_regression.r_squared
    assert all(point.fitted_adjusted is not None for point in report.points)


def test_gdp_ppp_is_log10_transformed_and_partial_year_coverage_is_visible():
    rows = [replace(row, indicator_code=GDP, mean=10.0 ** row.mean, available_years=2)
            if row.indicator_code == 'X' else replace(row, region=None)
            for row in known_rows()]
    report = AnalysisService(FakeAnalysisRepository(rows)).relationship(query(x_code=GDP))
    assert [point.x for point in report.points] == pytest.approx([0, 1, 2, 3, 4])
    assert report.simple_regression.slope == pytest.approx(2)
    assert report.log10_codes == (GDP,)
    assert [point.x_available_years for point in report.points] == [2] * 5
    assert len(report.points) == 5


def test_missing_region_never_drops_a_country():
    rows = [replace(row, region=None) for row in known_rows()]
    report = AnalysisService(FakeAnalysisRepository(rows)).relationship(query())
    assert report.sample_size == 5
    assert all(point.region is None for point in report.points)


def test_simple_and_adjusted_models_use_the_same_complete_countries():
    rows = known_rows()
    rows.extend(mean(index, 'Z', value) for index, value in enumerate((1, 3, 2, 5, 4)))
    rows.extend((mean(5, 'X', 100), mean(5, 'Y', -1000)))
    report = AnalysisService(FakeAnalysisRepository(rows)).relationship(query(control_code='Z'))
    assert report.sample_size == 5
    assert report.simple_regression.slope == pytest.approx(2)
    assert [(row.country_iso3, row.reason) for row in report.excluded] == [('C05', 'Missing Z mean.')]
    assert all(point.control_available_years == 5 for point in report.points)


@pytest.mark.parametrize(('bad_value', 'reason'), [(0, 'positive for log10'), (-1, 'positive for log10'),
                                                   (float('nan'), 'Non-finite'),
                                                   (float('inf'), 'Non-finite'), (None, 'Missing')])
def test_unusable_gdp_excludes_only_affected_country(bad_value, reason):
    rows = known_rows()
    rows.extend(mean(index, GDP, 1000 + index * 100) for index in range(5))
    rows.extend((mean(5, 'X', 100), mean(5, 'Y', 30), mean(5, GDP, bad_value)))
    report = AnalysisService(FakeAnalysisRepository(rows)).relationship(query(control_code=GDP))
    assert report.sample_size == 5
    assert len(report.excluded) == 1 and reason in report.excluded[0].reason


def test_zero_coverage_is_missing_even_if_a_mean_is_supplied():
    rows = known_rows() + [mean(5, 'X', 5), mean(5, 'Y', 14, years=0)]
    report = AnalysisService(FakeAnalysisRepository(rows)).relationship(query())
    assert report.sample_size == 5
    assert report.excluded[0].reason == 'Missing Y mean.'


@pytest.mark.parametrize('changes', [dict(first_year=2020), dict(first_year=1899), dict(last_year=2101),
                                    dict(y_code='X'), dict(control_code='X'), dict(control_code='Y')])
def test_invalid_query_fails_before_asking_for_data(changes):
    repository = FakeAnalysisRepository(known_rows())
    with pytest.raises(InvalidQueryError):
        AnalysisService(repository).relationship(query(**changes))
    assert repository.calls == []


def test_unknown_indicator_has_a_distinct_domain_error_and_does_not_read_means():
    repository = FakeAnalysisRepository(known_rows())
    with pytest.raises(UnknownIndicatorError, match='UNKNOWN'):
        AnalysisService(repository).relationship(query(x_code='UNKNOWN'))
    assert repository.calls == []


@pytest.mark.parametrize(('count', 'control'), [(0, None), (2, None), (3, 'Z')])
def test_too_few_complete_countries_is_rejected(count, control):
    rows = [row for row in known_rows() if int(row.country_iso3[1:]) < count]
    rows.extend(mean(index, 'Z', index % 2) for index in range(count))
    with pytest.raises(InvalidQueryError, match='complete data'):
        AnalysisService(FakeAnalysisRepository(rows)).relationship(query(control_code=control))


@pytest.mark.parametrize('constant', ['X', 'Y'])
def test_constant_axis_is_rejected_instead_of_returning_nan(constant):
    rows = [replace(row, mean=3) if row.indicator_code == constant else row for row in known_rows()]
    with pytest.raises(InvalidQueryError, match='must vary'):
        AnalysisService(FakeAnalysisRepository(rows)).relationship(query())


@pytest.mark.parametrize('values', [(1, 1, 1, 1, 1), (0, 2, 4, 6, 8)])
def test_constant_or_collinear_control_is_rejected(values):
    rows = known_rows() + [mean(index, 'Z', value) for index, value in enumerate(values)]
    with pytest.raises(InvalidQueryError, match='rank deficient'):
        AnalysisService(FakeAnalysisRepository(rows)).relationship(query(control_code='Z'))


def test_duplicate_country_indicator_mean_is_rejected():
    rows = known_rows() + [mean(0, 'X', 123)]
    with pytest.raises(InvalidQueryError, match='one value per country and indicator'):
        AnalysisService(FakeAnalysisRepository(rows)).relationship(query())
