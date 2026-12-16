"""Presentation owns Plotly traces, axes, colours and JSON serialisation."""
import json
from statistics import median

import plotly.graph_objects as go

from app.analysis_domain import RelationshipReport
from app.ml.domain import ClassificationReport
from app.ml.forecast import Explanation, ForecastReport


def figure_json(figure: go.Figure) -> dict:
    # Let Plotly convert its array types before sending the figure to FastAPI.
    return json.loads(figure.to_json())


def _layout(figure: go.Figure, *, x_title: str, y_title: str) -> None:
    figure.update_layout(
        template='plotly_white',
        paper_bgcolor='rgba(0,0,0,0)',
        plot_bgcolor='rgba(0,0,0,0)',
        font={'family': 'Segoe UI, sans-serif', 'color': '#24352f'},
        xaxis_title=x_title,
        yaxis_title=y_title,
        margin={'l': 65, 'r': 25, 't': 25, 'b': 65},
        legend={'orientation': 'h', 'y': 1.15},
        hovermode='closest',
    )


def relationship_figure(report: RelationshipReport) -> dict:
    def axis_title(indicator):
        label = f'{indicator.name} ({indicator.unit})' if indicator.unit else indicator.name
        return f'log10 {label}' if indicator.code in report.log10_codes else label

    figure = go.Figure()
    figure.add_scatter(
        x=[point.x for point in report.points],
        y=[point.y for point in report.points],
        text=[point.country_name for point in report.points],
        mode='markers',
        name='Countries',
        marker={'color': '#23644e', 'size': 10, 'line': {'width': 1, 'color': '#fffefa'}},
        hovertemplate='%{text}<br>x: %{x:.3f}<br>y: %{y:.3f}<extra></extra>',
    )

    # Draw both regression lines from left to right, regardless of country order.
    ordered_points = sorted(report.points, key=lambda point: point.x)
    predictor_values = [point.x for point in ordered_points]
    figure.add_scatter(
        x=predictor_values,
        y=[point.fitted for point in ordered_points],
        mode='lines',
        name='Simple regression',
        line={'color': '#ad5434', 'width': 2},
    )
    adjusted = report.adjusted_regression
    if adjusted:
        median_control = median(point.control for point in report.points)
        adjusted_values = [
            adjusted.intercept + adjusted.slope * predictor + adjusted.control_coefficient * median_control
            for predictor in predictor_values
        ]
        figure.add_scatter(
            x=predictor_values,
            y=adjusted_values,
            mode='lines',
            name='Adjusted fit · control held at median',
            line={'color': '#346d9b', 'width': 2, 'dash': 'dash'},
        )
    _layout(figure, x_title=axis_title(report.x_indicator), y_title=axis_title(report.y_indicator))
    return figure_json(figure)


def confusion_figure(report: ClassificationReport) -> dict:
    country_counts = [list(row) for row in report.confusion_matrix]
    figure = go.Figure()
    figure.add_heatmap(
        z=country_counts,
        x=['Predicted 0', 'Predicted 1'],
        y=['Actual 0', 'Actual 1'],
        text=country_counts,
        texttemplate='%{text}',
        colorscale=[[0, '#eef2ec'], [1, '#23644e']],
        showscale=False,
        hovertemplate='%{y}<br>%{x}<br>Countries: %{z}<extra></extra>',
    )
    _layout(figure, x_title='Predicted class', y_title='Actual class')
    figure.update_yaxes(autorange='reversed')
    figure.update_layout(height=320)
    return figure_json(figure)


def forecast_chart(report: ForecastReport) -> dict:
    values_by_year = {observation.year: observation.value for observation in report.history}
    years = list(range(min(values_by_year), report.next_year))
    # Keep missing years as gaps in the observed series.
    figure = go.Figure()
    figure.add_scatter(
        x=years,
        y=[values_by_year.get(year) for year in years],
        mode='lines+markers',
        name='Observed',
        line_color='#23644e',
        marker_size=6,
    )
    figure.add_scatter(
        x=[report.test_year, report.next_year],
        y=[report.naive, report.predicted],
        mode='lines+markers',
        name='Forecast',
        line={'dash': 'dot', 'color': '#ad5434'},
        marker={'symbol': 'diamond', 'size': [0, 10]},
    )
    _layout(figure, x_title='Year', y_title=report.indicator.unit or report.indicator.name)
    figure.update_xaxes(tickformat='d', dtick=2, tick0=report.next_year)
    figure.update_layout(margin_t=45, legend_y=1.03)
    return figure_json(figure)


def shap_importance(explanation: Explanation, unit: str) -> dict:
    """Compare the average absolute effect of each lag across the training sample."""
    figure = go.Figure()
    figure.add_bar(
        y=[f'Lag {effect.lag}' for effect in explanation.effects],
        x=[effect.importance for effect in explanation.effects],
        orientation='h',
        marker_color='#23644e',
        texttemplate='%{x:.3f}',
        hovertemplate='%{y}: %{x:.4f}<extra></extra>',
    )
    _layout(figure, x_title=f'Mean |SHAP| ({unit})', y_title='')
    figure.update_yaxes(autorange='reversed', type='category')
    return figure_json(figure)


def shap_waterfall(explanation: Explanation, unit: str, forecast_year: int, prediction: float) -> dict:
    """Show how the selected country's inputs move the model average to its forecast."""
    input_years = [str(forecast_year - effect.lag) for effect in explanation.effects]
    contributions = [effect.contribution for effect in explanation.effects]
    relative_steps = ['relative'] * len(contributions)
    contribution_labels = [f'{value:+.3f}' for value in contributions]

    figure = go.Figure()
    figure.add_waterfall(
        x=['Base', *input_years, 'Forecast'],
        measure=['absolute', *relative_steps, 'total'],
        y=[explanation.base_value, *contributions, 0],
        text=[f'{explanation.base_value:.3f}', *contribution_labels, f'{prediction:.3f}'],
        textposition='auto',
        increasing_marker_color='#23644e',
        decreasing_marker_color='#ad5434',
        totals_marker_color='#346d9b',
        hovertemplate='%{x}: %{text}<extra></extra>',
    )
    _layout(figure, x_title='Input year', y_title=unit)
    figure.update_xaxes(type='category')
    return figure_json(figure)
