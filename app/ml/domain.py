"""Plain values exchanged by the classification service and presentation layer."""
from dataclasses import dataclass, field
from typing import Any, Mapping


@dataclass(frozen=True)
class ParameterSpec:
    name: str
    label: str
    type: str
    default: int | float | str
    help: str
    minimum: int | float | None = None
    maximum: int | float | None = None
    choices: tuple[str, ...] = ()


@dataclass(frozen=True)
class AlgorithmSpec:
    name: str
    label: str
    description: str
    parameters: tuple[ParameterSpec, ...] = ()


@dataclass(frozen=True)
class ClassificationQuery:
    algorithm: str
    parameters: Mapping[str, Any] = field(default_factory=dict)
    validation: str = 'holdout'
    first_year: int = 2000
    last_year: int = 2004
    outcome_first_year: int = 2015
    outcome_last_year: int = 2019
    reduction_threshold_percent: float = 50.0
    test_size: float = 0.25
    random_state: int = 42
    scale: bool = True
    imputation: str = 'median'


@dataclass(frozen=True)
class ClassificationSettings:
    algorithm: str
    parameters: Mapping[str, int | float | str]
    validation: str
    first_year: int
    last_year: int
    outcome_first_year: int
    outcome_last_year: int
    reduction_threshold_percent: float
    test_size: float
    random_state: int
    scale: bool
    imputation: str


@dataclass(frozen=True)
class ClassificationMetrics:
    sensitivity: float | None
    specificity: float | None
    precision: float | None
    negative_predictive_value: float | None
    accuracy: float | None


@dataclass(frozen=True)
class CountryPrediction:
    country_iso3: str
    country_name: str
    actual: int
    predicted: int
    reduction_percent: float


@dataclass(frozen=True)
class ClassificationExclusion:
    country_iso3: str
    country_name: str
    reason: str


@dataclass(frozen=True)
class ClassificationReport:
    settings: ClassificationSettings
    sample_count: int
    training_count: int
    evaluated_count: int
    class_counts: tuple[int, int]
    feature_names: tuple[str, ...]
    partially_missing_count: int
    exclusions: tuple[ClassificationExclusion, ...]
    confusion_matrix: tuple[tuple[int, int], tuple[int, int]]
    metrics: ClassificationMetrics
    predictions: tuple[CountryPrediction, ...]
    warnings: tuple[str, ...]
