"""Typed HTTP models for the statistical relationship; no database objects."""
from pydantic import BaseModel, ConfigDict
from app.analysis_domain import RelationshipReport


class ResponseModel(BaseModel):
    model_config = ConfigDict(from_attributes=True, allow_inf_nan=False)


class FigureResponse(BaseModel):
    data: list[dict]
    layout: dict


class IndicatorModel(ResponseModel):
    code: str
    name: str
    unit: str | None


class RelationshipQueryModel(ResponseModel):
    x_code: str
    y_code: str
    first_year: int
    last_year: int
    control_code: str | None


class CorrelationModel(ResponseModel):
    value: float
    p_value: float


class RegressionModel(ResponseModel):
    intercept: float
    slope: float
    ci_low: float
    ci_high: float
    p_value: float
    r_squared: float
    control_coefficient: float | None


class PointModel(ResponseModel):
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


class ExclusionModel(ResponseModel):
    country_iso3: str
    country_name: str
    reason: str


class RelationshipResponse(ResponseModel):
    query: RelationshipQueryModel
    x_indicator: IndicatorModel
    y_indicator: IndicatorModel
    control_indicator: IndicatorModel | None
    sample_size: int
    points: list[PointModel]
    excluded: list[ExclusionModel]
    pearson: CorrelationModel
    spearman: CorrelationModel
    simple_regression: RegressionModel
    adjusted_regression: RegressionModel | None
    log10_codes: list[str]
    figure: FigureResponse

    @classmethod
    def from_report(cls, report: RelationshipReport, figure: dict) -> 'RelationshipResponse':
        from dataclasses import asdict
        return cls.model_validate({**asdict(report), 'sample_size': report.sample_size, 'figure': figure})
