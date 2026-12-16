import { makeTable, renderFields } from './dom.js';
import { formatValue, verdict } from './forecast-model.js';

function populateSelect(field, items, valueKey, labelKey, defaultValue) {
  if (!items.length) throw new Error('No forecast options available.');
  const options = items.map(item => new Option(item[labelKey], item[valueKey]));
  field.replaceChildren(...options);
  if (items.some(item => item[valueKey] === defaultValue)) {
    field.value = defaultValue;
  }
}

export class ForecastView {
  constructor(root) {
    this.get = selector => root.querySelector(selector);
    this.form = this.get('form');
    this.fields = this.form.elements;
    this.results = this.get('#forecast-results');
  }

  init({ models, countries, indicators }, onSubmit, onChange) {
    populateSelect(this.fields.algorithm, models, 'name', 'label', 'naive');
    populateSelect(this.fields.country_iso3, countries, 'iso3', 'name', 'ROU');
    populateSelect(this.fields.indicator_code, indicators, 'code', 'name', 'SH.DYN.MORT');

    this.form.addEventListener('submit', event => {
      event.preventDefault();
      onSubmit();
    });
    this.form.addEventListener('input', event => {
      const modelChanged = event.target === this.fields.algorithm;
      onChange(modelChanged);
    });
    this.busy(false);
  }

  model() {
    return this.fields.algorithm.value;
  }

  parameters(model) {
    this.get('#explain-option').hidden = !model.explainable;
    this.fields.explain.disabled = !model.explainable;
    this.fields.explain.checked = false;
    this.get('#description').textContent = model.description;
    renderFields(this.get('#parameters'), model);
  }

  query(model) {
    const parameters = {};
    for (const parameter of model.parameters) {
      const field = this.fields.namedItem(`parameter.${parameter.name}`);
      parameters[parameter.name] = field.valueAsNumber;
    }

    return {
      algorithm: model.name,
      indicator_code: this.fields.indicator_code.value,
      explain: model.explainable && this.fields.explain.checked,
      country_iso3: this.fields.country_iso3.value,
      lags: this.fields.lags.valueAsNumber,
      parameters,
    };
  }

  status(message, isError = false) {
    const status = this.get('[role=status]');
    status.textContent = message;
    status.classList.toggle('status-failed', isError);
  }

  busy(isRunning) {
    this.form.setAttribute('aria-busy', String(isRunning));
    this.get('button').disabled = isRunning;
  }

  clear() {
    this.results.hidden = true;
    this.get('#explanation').hidden = true;
    for (const chart of this.results.querySelectorAll('.plotly-figure')) {
      globalThis.Plotly?.purge(chart);
    }
  }

  plot(selector, figure) {
    const chart = this.get(selector);
    const showFallback = () => {
      chart.textContent = 'Chart unavailable. See the accompanying values.';
    };
    if (!globalThis.Plotly) return showFallback();

    const options = { responsive: true, displaylogo: false };
    globalThis.Plotly.react(chart, figure.data, figure.layout, options).catch(showFallback);
  }

  render(report, modelLabel) {
    this.results.hidden = false;
    const unit = report.indicator.unit ?? 'units';
    this.get('#outlook').textContent =
      `${report.country_name} · ${report.next_year} forecast: ${formatValue(report.predicted)}`;
    this.get('#reference').textContent = `${report.test_year} observed: ${formatValue(report.naive)}`;
    this.get('#series').textContent = `${report.indicator.name} · ${unit} · ${modelLabel}`;

    this.renderScores(report, unit);
    this.renderCountryPredictions(report, unit, modelLabel);
    this.plot('#trend', report.figure);
    if (report.explanation) this.renderExplanation(report, unit);
  }

  renderScores(report, unit) {
    const { metrics, baseline } = report;
    this.get('#test-year').textContent = `${report.test_year} test · ${report.predictions.length} countries`;
    makeTable(
      this.get('#scores'),
      `Trained on ${report.training_count} earlier country-years. Errors in ${unit}.`,
      ['Metric', 'Selected model', 'Last value'],
      [
        ['MAE', formatValue(metrics.mae), formatValue(baseline.mae)],
        ['RMSE', formatValue(metrics.rmse), formatValue(baseline.rmse)],
        ['R²', formatValue(metrics.r2), formatValue(baseline.r2)],
      ],
    );
    this.get('#verdict').textContent = verdict(report);
  }

  renderCountryPredictions(report, unit, modelLabel) {
    const rows = report.predictions.map(prediction => [
      prediction.country_name,
      formatValue(prediction.actual),
      formatValue(prediction.predicted),
      formatValue(prediction.naive),
    ]);
    makeTable(
      this.get('#country-scores'),
      `${report.test_year} · ${unit}`,
      ['Country', 'Observed', modelLabel, 'Naive'],
      rows,
    );
  }

  renderExplanation(report, unit) {
    const { explanation } = report;
    this.get('#explanation').hidden = false;
    this.get('#waterfall-title').textContent =
      `${report.country_name} · from model average to ${report.next_year}`;
    this.get('#shap-summary').textContent =
      `Overall importance uses ${explanation.sample_count} training rows. ` +
      `For ${report.country_name}, start at ${formatValue(explanation.base_value)} ` +
      `and add the signed contributions to reach ${formatValue(report.predicted)} ${unit}.`;

    const rows = explanation.effects.map(effect => [
      report.next_year - effect.lag,
      formatValue(effect.value),
      formatValue(effect.importance),
      (effect.contribution > 0 ? '+' : '') + formatValue(effect.contribution),
    ]);
    makeTable(
      this.get('#effects'),
      'Contributions use the same units as the forecast. Values are rounded for display.',
      ['Input year', 'Observed', 'Mean |SHAP|', 'Local contribution'],
      rows,
    );
    this.plot('#importance', report.importance_figure);
    this.plot('#waterfall', report.waterfall_figure);
  }
}
