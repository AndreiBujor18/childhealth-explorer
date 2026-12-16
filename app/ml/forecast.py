"""Plain inputs and results of a chronological evaluation."""
from dataclasses import dataclass, field
from app.analysis_domain import YearValue
from app.domain import IndicatorInfo
from app.ml.metrics import RegressionMetrics


@dataclass(frozen=True)
class ForecastQuery:
    algorithm: str
    country_iso3: str = 'ROU'
    indicator_code: str = 'SH.DYN.MORT'
    lags: int = 3
    parameters: dict = field(default_factory=dict)
    explain: bool = False


@dataclass(frozen=True)
class LagEffect:
    lag: int
    value: float
    importance: float
    contribution: float


@dataclass(frozen=True)
class Explanation:
    base_value: float
    sample_count: int
    effects: tuple[LagEffect, ...]


@dataclass(frozen=True)
class Prediction:
    country_iso3: str
    country_name: str
    actual: float
    predicted: float
    naive: float


@dataclass(frozen=True)
class ForecastReport:
    settings: ForecastQuery
    indicator: IndicatorInfo
    history: tuple[YearValue, ...]
    test_year: int
    training_count: int
    predictions: tuple[Prediction, ...]
    metrics: RegressionMetrics
    baseline: RegressionMetrics
    next_year: int
    predicted: float
    naive: float
    explanation: Explanation | None = None
