"""Expose metadata and evaluate an injected service; no SQL or estimator fitting here."""
from typing import Annotated
from fastapi import APIRouter, Depends
from app.controllers.api.analysis_errors import domain_errors_as_http
from app.controllers.api.figures import confusion_figure
from app.controllers.api.ml_schemas import AlgorithmResponse, ClassificationRequest, ClassificationResponse
from app.dependencies import get_classification_service
from app.ml.algorithms import ALGORITHMS
from app.services.classification_service import ClassificationService

router = APIRouter(prefix='/api/ml', tags=['machine learning'])


@router.get('/algorithms')
def algorithms() -> list[AlgorithmResponse]:
    """Parameter metadata is available without opening a database session."""
    return [AlgorithmResponse.model_validate(spec) for spec in ALGORITHMS]


@router.post('/classification/evaluations', responses={404: {'description': 'Unknown algorithm or indicator'},
                                                       422: {'description': 'Invalid settings or dataset'}})
def evaluate(body: ClassificationRequest,
             service: Annotated[ClassificationService, Depends(get_classification_service)]
             ) -> ClassificationResponse:
    """Evaluate countries with training-fold preprocessing; this request stores no run.

    Class 1 means at least the requested percentage mortality reduction between
    the early and later period. Confusion rows are actual, columns predicted [0,1].
    Holdout evaluates only its test countries; LOO evaluates every eligible country.
    """
    with domain_errors_as_http():
        report = service.evaluate(body.to_domain())
    return ClassificationResponse.from_report(report, confusion_figure(report))
