"""Create the HTML application and its documented read-only JSON API."""
from pathlib import Path
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from app.controllers import observation_controller, etl_controller
from app.controllers import period_average_page_controller
from app.controllers import lab5_page_controller
from app.controllers.api import API_DOCS_URL, reference_data_api, period_average_api
from app.controllers.api import analysis_api, ml_api, forecast_api
from app.views import templates


def create_app():
    app = FastAPI(title='ChildHealth Explorer', openapi_url='/api/openapi.json',
                  docs_url=API_DOCS_URL, redoc_url=None)
    app.mount('/static', StaticFiles(directory=str(Path(__file__).parent / 'static')), name='static')
    app.include_router(observation_controller.router)
    app.include_router(etl_controller.router)
    app.include_router(reference_data_api.router)
    app.include_router(period_average_api.router)
    app.include_router(period_average_page_controller.router)
    app.include_router(analysis_api.router)
    app.include_router(ml_api.router)
    app.include_router(forecast_api.router)
    app.include_router(lab5_page_controller.router)

    @app.exception_handler(RequestValidationError)
    async def invalid_request(request: Request, error: RequestValidationError):
        # Raw non-standard JSON NaN/Infinity must still produce a serialisable 422.
        detail = [{key: item[key] for key in ('type', 'loc', 'msg')} for item in error.errors()]
        return JSONResponse(status_code=422, content={'detail': detail})

    @app.exception_handler(ValueError)
    async def invalid_filters(request: Request, error: ValueError):
        return templates.TemplateResponse(request, 'error.html', {'message': str(error)}, status_code=400)

    return app


app = create_app()
