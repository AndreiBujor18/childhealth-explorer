"""Strict evaluation input and typed output, separate from estimators and ORM rows."""
from dataclasses import asdict
from typing import Any, Literal
from pydantic import BaseModel, ConfigDict, Field, StrictBool
from app.controllers.api.analysis_schemas import FigureResponse, ResponseModel, ExclusionModel
from app.ml.domain import ClassificationQuery


class ClassificationRequest(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True, allow_inf_nan=False)
    algorithm: str
    parameters: dict[str, Any] = Field(default_factory=dict)
    validation: Literal['holdout', 'loo'] = 'holdout'
    first_year: int = Field(default=2000, ge=1900, le=2100)
    last_year: int = Field(default=2004, ge=1900, le=2100)
    outcome_first_year: int = Field(default=2015, ge=1900, le=2100)
    outcome_last_year: int = Field(default=2019, ge=1900, le=2100)
    reduction_threshold_percent: float = Field(default=50, ge=0.001, le=100)
    test_size: float = Field(default=0.25, ge=0.1, le=0.5)
    random_state: int = Field(default=42, ge=0, le=2**32 - 1)
    scale: StrictBool = True
    imputation: Literal['median', 'mean'] = 'median'

    def to_domain(self) -> ClassificationQuery:
        return ClassificationQuery(**self.model_dump())


class ParameterResponse(ResponseModel):
    name: str
    label: str
    type: str
    default: int | float | str
    help: str
    minimum: int | float | None
    maximum: int | float | None
    choices: list[str]


class AlgorithmResponse(ResponseModel):
    name: str
    label: str
    description: str
    parameters: list[ParameterResponse]


class ClassificationSettingsResponse(ResponseModel):
    algorithm: str
    parameters: dict[str, int | float | str]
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


class MetricsResponse(ResponseModel):
    sensitivity: float | None
    specificity: float | None
    precision: float | None
    negative_predictive_value: float | None
    accuracy: float | None


class PredictionResponse(ResponseModel):
    country_iso3: str
    country_name: str
    actual: int
    predicted: int
    reduction_percent: float


class ClassificationResponse(ResponseModel):
    settings: ClassificationSettingsResponse
    sample_count: int
    training_count: int
    evaluated_count: int
    class_counts: tuple[int, int]
    feature_names: list[str]
    partially_missing_count: int
    exclusions: list[ExclusionModel]
    confusion_matrix: tuple[tuple[int, int], tuple[int, int]]
    metrics: MetricsResponse
    predictions: list[PredictionResponse]
    warnings: list[str]
    figure: FigureResponse

    @classmethod
    def from_report(cls, report, figure: dict) -> 'ClassificationResponse':
        return cls.model_validate({**asdict(report), 'figure': figure})
