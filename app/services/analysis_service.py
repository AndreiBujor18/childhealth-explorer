"""Country-level associations over injected means; no SQL, HTTP or figure objects."""
from dataclasses import replace
from math import isfinite, log10

import numpy as np
from scipy import stats
import statsmodels.api as sm

from app.analysis_domain import (
    AnalysisReader, CorrelationEstimate, CountryMean, ExcludedCountry, RegressionEstimate,
    RelationshipPoint, RelationshipQuery, RelationshipReport,
)
from app.errors import InvalidQueryError, UnknownIndicatorError


LOG10_INDICATORS = frozenset({'NY.GDP.PCAP.PP.KD', 'NY.GDP.PCAP.CD'})


def _validate(query: RelationshipQuery) -> tuple[str, ...]:
    if not 1900 <= query.first_year <= query.last_year <= 2100:
        raise InvalidQueryError('Years must be ordered and between 1900 and 2100.')
    codes = (query.x_code, query.y_code) + ((query.control_code,) if query.control_code else ())
    if len(set(codes)) != len(codes):
        raise InvalidQueryError('Select different indicators for x, y and the optional control.')
    return codes


def _country_points(rows: tuple[CountryMean, ...], codes: tuple[str, ...]):
    countries: dict[str, dict[str, CountryMean]] = {}
    for row in rows:
        if row.indicator_code not in codes:
            continue
        values = countries.setdefault(row.country_iso3, {})
        if row.indicator_code in values:
            raise InvalidQueryError('Country means must contain one value per country and indicator.')
        values[row.indicator_code] = row

    points = []
    excluded = []
    for iso3, values in sorted(countries.items(), key=lambda item: next(iter(item[1].values())).country_name):
        country = next(iter(values.values()))
        transformed = {}
        reasons = []
        for code in codes:
            row = values.get(code)
            if row is None or row.mean is None or row.available_years < 1:
                reasons.append(f'Missing {code} mean.')
                continue
            value = float(row.mean)
            if not isfinite(value):
                reasons.append(f'Non-finite {code} mean.')
                continue
            if code in LOG10_INDICATORS:
                if value <= 0:
                    reasons.append(f'{code} must be positive for log10.')
                    continue
                value = log10(value)
            transformed[code] = value
        if reasons:
            excluded.append(ExcludedCountry(iso3, country.country_name, ' '.join(reasons)))
            continue
        control_code = codes[2] if len(codes) == 3 else None
        points.append(RelationshipPoint(
            iso3, country.country_name, country.region,
            transformed[codes[0]], transformed[codes[1]],
            transformed[control_code] if control_code else None,
            values[codes[0]].available_years, values[codes[1]].available_years,
            values[control_code].available_years if control_code else None,
            0.0, None,
        ))
    return tuple(points), tuple(excluded)


def _fit(y: np.ndarray, design: np.ndarray) -> tuple[RegressionEstimate, np.ndarray]:
    if np.linalg.matrix_rank(design) != design.shape[1]:
        raise InvalidQueryError('Regression predictors must vary independently; the design is rank deficient.')
    fit = sm.OLS(y, design).fit()
    interval = fit.conf_int(alpha=0.05)[1]
    coefficient = RegressionEstimate(
        intercept=float(fit.params[0]), slope=float(fit.params[1]),
        ci_low=float(interval[0]), ci_high=float(interval[1]),
        p_value=float(fit.pvalues[1]), r_squared=float(fit.rsquared),
        control_coefficient=float(fit.params[2]) if design.shape[1] == 3 else None,
    )
    if not all(isfinite(value) for value in (
        coefficient.intercept, coefficient.slope, coefficient.ci_low,
        coefficient.ci_high, coefficient.p_value, coefficient.r_squared,
    )):
        raise InvalidQueryError('The selected data do not support finite regression estimates.')
    return coefficient, np.asarray(fit.predict(design))


class AnalysisService:
    def __init__(self, repository: AnalysisReader):
        self._repository = repository

    def relationship(self, query: RelationshipQuery) -> RelationshipReport:
        codes = _validate(query)
        indicators = {}
        for code in codes:
            indicator = self._repository.find_indicator(code)
            if indicator is None:
                raise UnknownIndicatorError(f'Unknown indicator {code!r}.')
            indicators[code] = indicator
        rows = self._repository.country_means(codes, query.first_year, query.last_year)
        points, excluded = _country_points(rows, codes)
        minimum = 4 if query.control_code else 3
        if len(points) < minimum:
            raise InvalidQueryError(f'At least {minimum} countries with complete data are needed.')
        x = np.asarray([point.x for point in points], dtype=float)
        y = np.asarray([point.y for point in points], dtype=float)
        if np.ptp(x) == 0 or np.ptp(y) == 0:
            raise InvalidQueryError('Both x and y must vary between countries.')

        pearson_result = stats.pearsonr(x, y)
        spearman_result = stats.spearmanr(x, y)
        pearson = CorrelationEstimate(float(pearson_result.statistic), float(pearson_result.pvalue))
        spearman = CorrelationEstimate(float(spearman_result.statistic), float(spearman_result.pvalue))
        if not all(isfinite(value) for value in (
            pearson.value, pearson.p_value, spearman.value, spearman.p_value,
        )):
            raise InvalidQueryError('The selected data do not support finite correlations.')

        simple, fitted = _fit(y, np.column_stack((np.ones(len(points)), x)))
        adjusted = None
        fitted_adjusted = None
        if query.control_code:
            control = np.asarray([point.control for point in points], dtype=float)
            adjusted, fitted_adjusted = _fit(y, np.column_stack((np.ones(len(points)), x, control)))
        points = tuple(replace(
            point, fitted=float(fitted[index]),
            fitted_adjusted=float(fitted_adjusted[index]) if fitted_adjusted is not None else None,
        ) for index, point in enumerate(points))
        return RelationshipReport(
            query, indicators[query.x_code], indicators[query.y_code],
            indicators[query.control_code] if query.control_code else None,
            points, excluded, pearson, spearman, simple, adjusted,
            tuple(code for code in codes if code in LOG10_INDICATORS),
        )
