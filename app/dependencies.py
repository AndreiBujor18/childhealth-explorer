"""Composition root: wire sessions, repositories and services through Depends."""
from typing import Annotated
from fastapi import Depends
from sqlalchemy.orm import Session
from app.database import get_db
from app.repositories.observation_repository import ObservationRepository
from app.services.observation_service import ObservationService
from app.services.etl_service import EtlService
from app.repositories.period_average_repository import PeriodAverageRepository
from app.services.period_average_service import PeriodAverageService
from app.repositories.analysis_repository import AnalysisRepository
from app.services.analysis_service import AnalysisService
from app.services.classification_service import ClassificationService
from app.services.forecast_service import ForecastService
from app.database import get_session_factory
from etl.jobs import extraction_jobs, import_jobs
from threading import Lock

PIPELINE_LOCK = Lock()


def get_observation_service(session: Annotated[Session, Depends(get_db)]) -> ObservationService:
    return ObservationService(ObservationRepository(session))


def get_etl_service() -> EtlService:
    return EtlService(extraction_jobs(), import_jobs(get_session_factory()), lock=PIPELINE_LOCK)


def get_period_average_service(session: Annotated[Session, Depends(get_db)]) -> PeriodAverageService:
    return PeriodAverageService(PeriodAverageRepository(session))


def get_analysis_service(session: Annotated[Session, Depends(get_db)]) -> AnalysisService:
    return AnalysisService(AnalysisRepository(session))


def get_classification_service(session: Annotated[Session, Depends(get_db)]) -> ClassificationService:
    return ClassificationService(AnalysisRepository(session))


def get_forecast_service(session: Annotated[Session, Depends(get_db)]) -> ForecastService:
    return ForecastService(AnalysisRepository(session))
