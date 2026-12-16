"""Plain country-level inputs shared by statistics and machine learning."""
from dataclasses import dataclass
from typing import Protocol
from app.domain import IndicatorInfo


@dataclass(frozen=True)
class YearValue:
    country_iso3: str
    country_name: str
    year: int
    value: float


class YearlyReader(Protocol):
    def find_indicator(self, code: str) -> IndicatorInfo | None: ...

    def all_yearly_values(self, code: str) -> tuple[YearValue, ...]: ...


@dataclass(frozen=True)
class CountryMean:
    country_iso3: str
    country_name: str
    region: str | None
    indicator_code: str
    mean: float | None
    available_years: int


class AnalysisReader(Protocol):
    def find_indicator(self, code: str) -> IndicatorInfo | None: ...

    def country_means(self, indicator_codes: tuple[str, ...], first_year: int,
                      last_year: int) -> tuple[CountryMean, ...]: ...


@dataclass(frozen=True)
class RelationshipQuery:
    x_code: str = 'IM_MCV1'
    y_code: str = 'SH.DYN.MORT'
    first_year: int = 2015
    last_year: int = 2019
    control_code: str | None = 'NY.GDP.PCAP.PP.KD'


@dataclass(frozen=True)
class CorrelationEstimate:
    value: float
    p_value: float


@dataclass(frozen=True)
class RegressionEstimate:
    intercept: float
    slope: float
    ci_low: float
    ci_high: float
    p_value: float
    r_squared: float
    control_coefficient: float | None = None


@dataclass(frozen=True)
class RelationshipPoint:
    country_iso3: str
    country_name: str
    region: str | None
    x: float
    y: float
    control: float | None
    x_available_years: int
    y_available_years: int
    control_available_years: int | None
    fitted: float
    fitted_adjusted: float | None


@dataclass(frozen=True)
class ExcludedCountry:
    country_iso3: str
    country_name: str
    reason: str


@dataclass(frozen=True)
class RelationshipReport:
    query: RelationshipQuery
    x_indicator: IndicatorInfo
    y_indicator: IndicatorInfo
    control_indicator: IndicatorInfo | None
    points: tuple[RelationshipPoint, ...]
    excluded: tuple[ExcludedCountry, ...]
    pearson: CorrelationEstimate
    spearman: CorrelationEstimate
    simple_regression: RegressionEstimate
    adjusted_regression: RegressionEstimate | None
    log10_codes: tuple[str, ...]

    @property
    def sample_size(self) -> int:
        return len(self.points)
