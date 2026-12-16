"""Translate forecast requests and present the service's paired scores."""
from dataclasses import asdict
from typing import Annotated

from fastapi import APIRouter, Depends

from app.controllers.api.analysis_errors import domain_errors_as_http
from app.controllers.api.figures import forecast_chart, shap_importance, shap_waterfall
from app.controllers.api.forecast_schemas import ForecastRequest, ForecastResponse, RegressorResponse
from app.dependencies import get_forecast_service
from app.services.forecast_service import ForecastService

router = APIRouter(prefix='/api/ml', tags=['machine learning'])


@router.get('/regressors')
def regressors() -> list[RegressorResponse]:
    return [
        RegressorResponse.model_validate(regressor)
        for regressor in ForecastService.list_regressors()
    ]


@router.post(
    '/forecast/evaluations',
    responses={
        404: {'description': 'Unknown indicator or regressor'},
        422: {'description': 'Invalid settings or incomplete data'},
    },
)
def evaluate(
    body: ForecastRequest,
    service: Annotated[ForecastService, Depends(get_forecast_service)],
) -> ForecastResponse:
    """Score the last observed year across countries, then refit for the selected country's next year."""
    with domain_errors_as_http():
        report = service.evaluate(body.to_domain())

    # The chart already contains the historical observations.
    response = asdict(report)
    response.pop('history')
    response['country_name'] = report.history[-1].country_name
    response['figure'] = forecast_chart(report)

    if report.explanation:
        unit = report.indicator.unit or 'Indicator units'
        response['importance_figure'] = shap_importance(report.explanation, unit)
        response['waterfall_figure'] = shap_waterfall(
            report.explanation, unit, forecast_year=report.next_year, prediction=report.predicted
        )
    return ForecastResponse.model_validate(response)
