"""Page shells and matching local Plotly.js; data is requested through the JSON API."""
from functools import lru_cache
from fastapi import APIRouter, Request, Response
from fastapi.responses import HTMLResponse
from plotly.offline import get_plotlyjs
from app.views import templates

router = APIRouter(include_in_schema=False)


@lru_cache(maxsize=1)
def _javascript() -> str:
    return get_plotlyjs()


@router.get('/assets/plotly.js')
def plotly_javascript() -> Response:
    return Response(_javascript(), media_type='application/javascript',
                    headers={'Cache-Control': 'public, max-age=3600'})


@router.get('/analysis', response_class=HTMLResponse)
def show_analysis(request: Request) -> HTMLResponse:
    return templates.TemplateResponse(request, 'analysis.html', {})


@router.get('/classification', response_class=HTMLResponse)
def show_classification(request: Request) -> HTMLResponse:
    return templates.TemplateResponse(request, 'classification.html', {})


@router.get('/forecast', response_class=HTMLResponse)
def show_forecast(request: Request) -> HTMLResponse:
    return templates.TemplateResponse(request, 'forecast.html', {})
