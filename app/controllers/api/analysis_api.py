"""HTTP request parsing, response models and figures; only the service is called."""
from typing import Annotated
from fastapi import APIRouter, Depends, Query
from app.analysis_domain import RelationshipQuery
from app.controllers.api.analysis_errors import domain_errors_as_http
from app.controllers.api.analysis_schemas import RelationshipResponse
from app.controllers.api.figures import relationship_figure
from app.dependencies import get_analysis_service
from app.services.analysis_service import AnalysisService

router = APIRouter(prefix='/api/analysis', tags=['analysis'])


@router.get('/relationship', responses={404: {'description': 'Unknown indicator'},
                                       422: {'description': 'Invalid or insufficient analysis data'}})
def relationship(service: Annotated[AnalysisService, Depends(get_analysis_service)],
                 x_code: str = 'IM_MCV1', y_code: str = 'SH.DYN.MORT',
                 control_code: str = 'NY.GDP.PCAP.PP.KD',
                 first_year: Annotated[int, Query(ge=1900, le=2100)] = 2015,
                 last_year: Annotated[int, Query(ge=1900, le=2100)] = 2019) -> RelationshipResponse:
    """One BTSX mean per country; GDP uses log10. Empty control_code disables adjustment.

    Complete-case Pearson/Spearman and OLS coefficients with 95% intervals and R².
    The figure, its axes and fitted lines are constructed in Python. No causal claim.
    """
    with domain_errors_as_http():
        report = service.relationship(RelationshipQuery(x_code, y_code, first_year, last_year,
                                                        control_code or None))
    return RelationshipResponse.from_report(report, relationship_figure(report))
