"""Public forecast contracts. Keep estimators and database objects private."""
from typing import Any
from pydantic import BaseModel, ConfigDict, Field
from app.controllers.api.analysis_schemas import FigureResponse, IndicatorModel, ResponseModel
from app.ml.forecast import ForecastQuery
from app.controllers.api.ml_schemas import AlgorithmResponse


class RegressorResponse(AlgorithmResponse):
    explainable: bool


class ForecastRequest(BaseModel):
    model_config = ConfigDict(strict=True, extra='forbid', allow_inf_nan=False)
    algorithm: str
    country_iso3: str = Field(default='ROU', pattern='^[A-Z]{3}$')
    indicator_code: str = Field(default='SH.DYN.MORT', min_length=1, max_length=100, pattern=r'^[^\x00]+$')
    lags: int = Field(default=3, ge=1, le=5)
    parameters: dict[str, Any] = Field(default_factory=dict)
    explain: bool = False

    def to_domain(self):
        return ForecastQuery(**self.model_dump())


class ForecastScores(ResponseModel):
    mae: float
    rmse: float
    r2: float | None


class CountryScore(ResponseModel):
    country_iso3: str
    country_name: str
    actual: float
    predicted: float
    naive: float


class LagEffectResponse(ResponseModel):
    lag: int
    value: float
    importance: float
    contribution: float


class ExplanationResponse(ResponseModel):
    base_value: float
    sample_count: int
    effects: list[LagEffectResponse]


class ForecastResponse(ResponseModel):
    settings: ForecastRequest
    indicator: IndicatorModel
    country_name: str
    test_year: int
    training_count: int
    predictions: list[CountryScore]
    metrics: ForecastScores
    baseline: ForecastScores
    next_year: int
    predicted: float
    naive: float
    figure: FigureResponse
    explanation: ExplanationResponse | None
    importance_figure: FigureResponse | None = None
    waterfall_figure: FigureResponse | None = None
