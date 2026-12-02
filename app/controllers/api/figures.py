"""Presentation owns Plotly traces, axes, colours and JSON serialisation."""
import json
from statistics import median
import plotly.graph_objects as go


def figure_json(figure: go.Figure) -> dict:
    # Plotly's encoder handles array types; a normal JSON object reaches FastAPI.
    return json.loads(figure.to_json())


def _layout(figure, *, x_title, y_title):
    figure.update_layout(template='plotly_white', paper_bgcolor='rgba(0,0,0,0)',
                         plot_bgcolor='rgba(0,0,0,0)', font={'family': 'Segoe UI, sans-serif', 'color': '#24352f'},
                         xaxis_title=x_title, yaxis_title=y_title,
                         margin={'l': 65, 'r': 25, 't': 25, 'b': 65},
                         legend={'orientation': 'h', 'y': 1.15}, hovermode='closest')


def relationship_figure(report) -> dict:
    def title(indicator):
        label = f'{indicator.name} ({indicator.unit})' if indicator.unit else indicator.name
        return f'log10 {label}' if indicator.code in report.log10_codes else label

    points = report.points
    ordered = sorted(points, key=lambda p: p.x)
    figure = go.Figure(go.Scatter(x=[p.x for p in points], y=[p.y for p in points],
                                  text=[p.country_name for p in points], mode='markers', name='Countries',
                                  marker={'color': '#23644e', 'size': 10, 'line': {'width': 1, 'color': '#fffefa'}},
                                  hovertemplate='%{text}<br>x: %{x:.3f}<br>y: %{y:.3f}<extra></extra>'))
    figure.add_trace(go.Scatter(x=[p.x for p in ordered], y=[p.fitted for p in ordered], mode='lines',
                                name='Simple regression', line={'color': '#ad5434', 'width': 2}))
    adjusted = report.adjusted_regression
    if adjusted:
        control = median(p.control for p in points)
        fitted = [adjusted.intercept + adjusted.slope * p.x + adjusted.control_coefficient * control
                  for p in ordered]
        figure.add_trace(go.Scatter(x=[p.x for p in ordered], y=fitted, mode='lines',
                                    name='Adjusted fit · control held at median',
                                    line={'color': '#346d9b', 'width': 2, 'dash': 'dash'}))
    _layout(figure, x_title=title(report.x_indicator), y_title=title(report.y_indicator))
    return figure_json(figure)


def confusion_figure(report) -> dict:
    figure = go.Figure(go.Heatmap(z=[list(row) for row in report.confusion_matrix],
                                  x=['Predicted 0', 'Predicted 1'], y=['Actual 0', 'Actual 1'],
                                  text=[list(row) for row in report.confusion_matrix], texttemplate='%{text}',
                                  colorscale=[[0, '#eef2ec'], [1, '#23644e']], showscale=False,
                                  hovertemplate='%{y}<br>%{x}<br>Countries: %{z}<extra></extra>'))
    _layout(figure, x_title='Predicted class', y_title='Actual class')
    figure.update_yaxes(autorange='reversed')
    figure.update_layout(height=320)
    return figure_json(figure)
