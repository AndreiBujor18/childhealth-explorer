"""Server figures preserve exact values and distinguish a fixed-control fitted line."""
from dataclasses import replace
from types import SimpleNamespace
import pytest
from app.controllers.api.figures import confusion_figure, relationship_figure
from app.services.analysis_service import AnalysisService
from tests.test_analysis_service import FakeAnalysisRepository, known_rows, query, mean


def test_scatter_axes_hover_and_regression_are_constructed_in_python():
    report = AnalysisService(FakeAnalysisRepository(known_rows())).relationship(query())
    figure = relationship_figure(report)
    assert set(figure) == {'data', 'layout'}
    assert figure['data'][0]['x'] == [point.x for point in report.points]
    assert figure['data'][0]['text'][0] == 'Country 00'
    assert figure['layout']['xaxis']['title']['text'] == 'Indicator X (unit)'
    assert figure['layout']['yaxis']['title']['text'] == 'Indicator Y (unit)'
    assert figure['data'][1]['y'] == pytest.approx([3, 5, 7, 9, 11])


def test_adjusted_line_holds_control_at_median_instead_of_joining_country_predictions():
    rows = known_rows() + [mean(i, 'Z', (i % 3) ** 2) for i in range(5)]
    report = AnalysisService(FakeAnalysisRepository(rows)).relationship(query(control_code='Z'))
    figure = relationship_figure(replace(report, log10_codes=('X',)))
    adjusted = report.adjusted_regression
    expected = [adjusted.intercept + adjusted.slope * point.x + adjusted.control_coefficient
                for point in sorted(report.points, key=lambda p: p.x)]
    assert figure['data'][2]['y'] == pytest.approx(expected)
    assert 'control held at median' in figure['data'][2]['name']
    assert figure['layout']['xaxis']['title']['text'].startswith('log10 ')


def test_confusion_figure_has_actual_rows_predicted_columns_and_exact_counts():
    figure = confusion_figure(SimpleNamespace(confusion_matrix=((3, 2), (1, 4))))
    heatmap = figure['data'][0]
    assert heatmap['z'] == [[3, 2], [1, 4]]
    assert heatmap['x'] == ['Predicted 0', 'Predicted 1']
    assert heatmap['y'] == ['Actual 0', 'Actual 1']
    assert figure['layout']['yaxis']['autorange'] == 'reversed'
