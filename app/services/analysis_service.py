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
    codes = (query.x_code, query.y_code)
    if query.control_code:
        codes += (query.control_code,)
    if len(set(codes)) != len(codes):
        raise InvalidQueryError('Select different indicators for x, y and the optional control.')
    return codes


def _country_points(rows: tuple[CountryMean, ...], codes: tuple[str, ...]):
    predictor_code, outcome_code = codes[:2]
    control_code = codes[2] if len(codes) == 3 else None
    countries: dict[str, CountryMean] = {}
    means_by_country: dict[str, dict[str, CountryMean]] = {}
    for row in rows:
        if row.indicator_code not in codes:
            continue
        countries.setdefault(row.country_iso3, row)
        values = means_by_country.setdefault(row.country_iso3, {})
        if row.indicator_code in values:
            raise InvalidQueryError('Country means must contain one value per country and indicator.')
        values[row.indicator_code] = row

    points = []
    excluded = []
    for country in sorted(countries.values(), key=lambda row: row.country_name):
        iso3 = country.country_iso3
        values = means_by_country[iso3]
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
        points.append(RelationshipPoint(
            country_iso3=iso3,
            country_name=country.country_name,
            region=country.region,
            x=transformed[predictor_code],
            y=transformed[outcome_code],
            control=transformed[control_code] if control_code else None,
            x_available_years=values[predictor_code].available_years,
            y_available_years=values[outcome_code].available_years,
            control_available_years=values[control_code].available_years if control_code else None,
            fitted=0.0,
            fitted_adjusted=None,
        ))
    return tuple(points), tuple(excluded)


def _fit_regression(
    outcome_values: np.ndarray,
    predictor_values: np.ndarray,
    control_values: np.ndarray | None = None,
) -> tuple[RegressionEstimate, np.ndarray]:
    # The first column estimates the intercept. The second estimates the slope of interest.
    columns = [np.ones(len(outcome_values)), predictor_values]
    if control_values is not None:
        columns.append(control_values)
    design_matrix = np.column_stack(columns)
    if np.linalg.matrix_rank(design_matrix) != design_matrix.shape[1]:
        raise InvalidQueryError('Regression predictors must vary independently; the design is rank deficient.')

    fitted_model = sm.OLS(outcome_values, design_matrix).fit()
    slope_lower, slope_upper = fitted_model.conf_int(alpha=0.05)[1]
    estimate = RegressionEstimate(
        intercept=float(fitted_model.params[0]),
        slope=float(fitted_model.params[1]),
        ci_low=float(slope_lower),
        ci_high=float(slope_upper),
        p_value=float(fitted_model.pvalues[1]),
        r_squared=float(fitted_model.rsquared),
        control_coefficient=float(fitted_model.params[2]) if control_values is not None else None,
    )
    if not all(isfinite(value) for value in (
        estimate.intercept, estimate.slope, estimate.ci_low,
        estimate.ci_high, estimate.p_value, estimate.r_squared,
    )):
        raise InvalidQueryError('The selected data do not support finite regression estimates.')
    return estimate, np.asarray(fitted_model.predict(design_matrix))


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
        predictor_values = np.asarray([point.x for point in points], dtype=float)
        outcome_values = np.asarray([point.y for point in points], dtype=float)
        if np.ptp(predictor_values) == 0 or np.ptp(outcome_values) == 0:
            raise InvalidQueryError('Both x and y must vary between countries.')

        pearson_result = stats.pearsonr(predictor_values, outcome_values)
        spearman_result = stats.spearmanr(predictor_values, outcome_values)
        pearson = CorrelationEstimate(float(pearson_result.statistic), float(pearson_result.pvalue))
        spearman = CorrelationEstimate(float(spearman_result.statistic), float(spearman_result.pvalue))
        if not all(isfinite(value) for value in (
            pearson.value, pearson.p_value, spearman.value, spearman.p_value,
        )):
            raise InvalidQueryError('The selected data do not support finite correlations.')

        simple_regression, simple_predictions = _fit_regression(outcome_values, predictor_values)
        adjusted_regression = None
        adjusted_predictions = None
        if query.control_code:
            control_values = np.asarray([point.control for point in points], dtype=float)
            adjusted_regression, adjusted_predictions = _fit_regression(
                outcome_values, predictor_values, control_values
            )

        fitted_points = []
        for index, point in enumerate(points):
            adjusted_value = float(adjusted_predictions[index]) if adjusted_predictions is not None else None
            fitted_points.append(replace(
                point,
                fitted=float(simple_predictions[index]),
                fitted_adjusted=adjusted_value,
            ))
        return RelationshipReport(
            query=query,
            x_indicator=indicators[query.x_code],
            y_indicator=indicators[query.y_code],
            control_indicator=indicators[query.control_code] if query.control_code else None,
            points=tuple(fitted_points),
            excluded=excluded,
            pearson=pearson,
            spearman=spearman,
            simple_regression=simple_regression,
            adjusted_regression=adjusted_regression,
            log10_codes=tuple(code for code in codes if code in LOG10_INDICATORS),
        )
