import { node, makeTable, renderFields } from './dom.js';
/** DOM presentation and Plotly rendering. API text is never inserted as HTML. */
import { METRICS, changedSettings, flattenSettings, historyFigure, scoreText } from './classification-model.js?v=5.1';

const SETTING_LABELS = { algorithm: 'Algorithm', validation: 'Validation', first_year: 'Early from', last_year: 'Early to',
  outcome_first_year: 'Outcome from', outcome_last_year: 'Outcome to', reduction_threshold_percent: 'Threshold %',
  test_size: 'Test fraction', random_state: 'Seed', scale: 'Scale', imputation: 'Imputation' };

function settingsSummary(settings) {
  const parameters = Object.entries(settings.parameters)
    .map(([name, value]) => `${name}=${value}`)
    .join(', ');
  const model = parameters ? `${settings.algorithm} (${parameters})` : settings.algorithm;
  const validation = settings.validation === 'loo'
    ? 'Leave-one-out'
    : `Holdout, test ${settings.test_size * 100}%, seed ${settings.random_state}`;
  const scaling = settings.scale ? 'Scaled' : 'Unscaled';
  return `${model} · ${validation} · ${scaling} · ${settings.imputation} imputation`;
}

export class ClassificationView {
  constructor(root) {
    this.root = root;
    this.form = root.querySelector('#classification-form');
    this.algorithm = root.querySelector('#classification-algorithm');
    this.validation = root.querySelector('#classification-validation');
    this.results = root.querySelector('#classification-results');
    this.status = root.querySelector('#classification-status');
    this.versions = new Map();
  }

  renderAlgorithms(algorithms) {
    this.algorithm.replaceChildren(...algorithms.map(item => {
      const option = node('option', item.label);
      option.value = item.name;
      return option;
    }));
    this.algorithm.value = algorithms.some(item => item.name === 'baseline') ? 'baseline' : algorithms[0].name;
    this.algorithm.disabled = false;
    this.form.querySelector('button').disabled = false;
  }

  algorithmName() { return this.algorithm.value; }

  renderParameters(algorithm) {
    this.root.querySelector('#algorithm-description').textContent = algorithm.description;
    renderFields(this.root.querySelector('#algorithm-parameters'), algorithm);
  }

  bind({ submit, change, algorithm, selectRun, clearHistory }) {
    this.form.addEventListener('invalid', event => {
      const details = event.target.closest('details');
      if (details) details.open = true;
      this.showStatus(event.target.validationMessage, true);
    }, true);
    this.form.addEventListener('submit', event => { event.preventDefault(); submit(); });
    this.form.addEventListener('input', event => { if (event.target !== this.algorithm) change(); });
    this.form.addEventListener('change', event => { if (event.target === this.algorithm) algorithm(); else change(); });
    this.root.querySelector('#history-table').addEventListener('change', event => {
      if (event.target.matches('input[data-run]')) selectRun(Number(event.target.dataset.run), event.target.checked);
    });
    this.root.querySelector('#clear-history').addEventListener('click', clearHistory);
  }

  updateValidation() {
    const usesHoldout = this.validation.value === 'holdout';
    const holdoutFields = this.root.querySelector('#holdout-settings');
    holdoutFields.hidden = !usesHoldout;
    for (const input of holdoutFields.querySelectorAll('input')) {
      input.disabled = !usesHoldout;
    }
  }

  readQuery(algorithm) {
    const fieldValue = name => this.form.elements.namedItem(name).value;
    const numericValue = name => Number(fieldValue(name));
    const usesHoldout = this.validation.value === 'holdout';
    const parameters = {};
    for (const parameter of algorithm?.parameters ?? []) {
      const fieldName = `parameter.${parameter.name}`;
      parameters[parameter.name] = parameter.type === 'choice'
        ? fieldValue(fieldName)
        : numericValue(fieldName);
    }

    return {
      algorithm: this.algorithm.value,
      parameters,
      validation: this.validation.value,
      first_year: numericValue('first_year'),
      last_year: numericValue('last_year'),
      outcome_first_year: numericValue('outcome_first_year'),
      outcome_last_year: numericValue('outcome_last_year'),
      reduction_threshold_percent: numericValue('reduction_threshold_percent'),
      test_size: usesHoldout ? numericValue('test_size') : 0.25,
      random_state: usesHoldout ? numericValue('random_state') : 42,
      scale: fieldValue('scale') === 'true',
      imputation: fieldValue('imputation'),
    };
  }

  setBusy(busy) {
    this.form.setAttribute('aria-busy', String(busy));
  }

  showStatus(message, isError = false) {
    this.status.textContent = message;
    this.status.classList.toggle('status-failed', isError);
  }

  clearResults() {
    this.results.hidden = true;
    this.versions.set('confusion-chart', (this.versions.get('confusion-chart') ?? 0) + 1);
    if (globalThis.Plotly) globalThis.Plotly.purge(this.root.querySelector('#confusion-chart'));
  }

  renderReport(report, id) {
    this.results.hidden = false;
    const settings = report.settings;
    this.root.querySelector('#classification-result-title').textContent = `Run ${id}: last evaluation`;
    this.root.querySelector('#classification-sample').textContent = `${report.evaluated_count} evaluated · ${report.sample_count} available`;
    this.root.querySelector('#classification-settings').textContent = settingsSummary(settings);
    this.root.querySelector('#classification-target').textContent = `Class 1: mortality fell by at least ${settings.reduction_threshold_percent}% from ${settings.first_year}–${settings.last_year} to ${settings.outcome_first_year}–${settings.outcome_last_year}. Class 0: a smaller reduction. Dataset: ${report.class_counts[0]} class 0, ${report.class_counts[1]} class 1. ${report.training_count} training countries per ${settings.validation === 'loo' ? 'leave-one-out fold' : 'split'}; ${report.partially_missing_count} countries have a partially missing feature vector.`;
    this.root.querySelector('#classification-warnings').replaceChildren(...report.warnings.map(message => node('li', message)));
    makeTable(this.root.querySelector('#confusion-table'), 'Rows are actual classes; columns are model predictions.', ['Actual class', 'Predicted 0', 'Predicted 1'],
      [['0 — below threshold', ...report.confusion_matrix[0]], ['1 — reached threshold', ...report.confusion_matrix[1]]]);
    makeTable(this.root.querySelector('#classification-metrics'), 'Validation scores, reported as percentages.', ['Metric', 'Score', 'Meaning'], METRICS.map(metric => [metric.label, scoreText(report.metrics[metric.key]), node('span', metric.explanation, 'metric-explanation')]));
    const mistakes = report.predictions.filter(item => item.actual !== item.predicted).length;
    this.root.querySelector('#classification-errors').textContent = `${mistakes} ${mistakes === 1 ? 'incorrect prediction' : 'incorrect predictions'}`;
    makeTable(this.root.querySelector('#classification-predictions'), 'Only countries evaluated outside the training fold are listed.', ['Country', 'Mortality reduction', 'Actual', 'Predicted', 'Result'],
      report.predictions.map(item => [item.country_name, `${item.reduction_percent.toFixed(1)}%`, item.actual, item.predicted,
        node('span', item.actual === item.predicted ? 'Correct' : 'Incorrect', item.actual === item.predicted ? '' : 'prediction-error')]));
    this.root.querySelector('#classification-exclusions').hidden = !report.exclusions.length;
    this.root.querySelector('#classification-exclusion-summary').textContent = `${report.exclusions.length} countries excluded`;
    this.root.querySelector('#classification-exclusion-list').replaceChildren(...report.exclusions.map(item => node('li', `${item.country_name}: ${item.reason}`)));
    this.renderFigure('confusion-chart', 'classification-chart-notice', report.figure);
  }

  renderHistory(runs) {
    const section = this.root.querySelector('#run-history'); section.hidden = !runs.length;
    const focusedRun = this.root.querySelector('#history-table').contains(document.activeElement) ? document.activeElement.dataset.run : null;
    const rows = runs.map((run, index) => {
      const select = document.createElement('input'); select.type = 'checkbox'; select.checked = run.selected;
      select.dataset.run = String(run.id); select.className = 'history-select'; select.setAttribute('aria-label', `Include run ${run.id} in chart`);
      const label = node('label', `Run ${run.id} `); label.prepend(select);
      const differences = changedSettings(runs[index - 1]?.report.settings, run.report.settings);
      const settings = node('div', '', 'history-settings');
      for (const [name, value] of Object.entries(flattenSettings(run.report.settings))) {
        if (run.report.settings.validation === 'loo' && ['test_size', 'random_state'].includes(name)) continue;
        const label = SETTING_LABELS[name] ?? name.replace('parameters.', '');
        const text = typeof value === 'boolean' ? (value ? 'yes' : 'no') : value;
        const part = node('span', `${label}: ${text}`, `setting-part${differences.includes(name) ? ' setting-changed' : ''}`);
        if (differences.includes(name)) { part.title = 'Changed from the preceding run'; part.append(node('span', ' (changed)', 'sr-only')); }
        settings.append(part);
      }
      return [label, settings, `${run.report.evaluated_count} / ${run.report.sample_count}`, ...METRICS.map(metric => scoreText(run.report.metrics[metric.key]))];
    });
    const historyTable = this.root.querySelector('#history-table'); historyTable.className = 'history-table';
    makeTable(historyTable, 'Runs from this tab. Changing the data periods or validation method also changes the experiment being compared.', ['Run', 'Settings', 'Evaluated / all', ...METRICS.map(metric => metric.label)], rows);
    if (focusedRun) historyTable.querySelector(`input[data-run="${focusedRun}"]`)?.focus({ preventScroll: true });
    const selected = runs.filter(run => run.selected);
    const notice = this.root.querySelector('#history-chart-notice');
    if (!selected.length) {
      this.versions.set('history-chart', (this.versions.get('history-chart') ?? 0) + 1);
      this.root.querySelector('#history-chart').hidden = true;
      notice.hidden = false; notice.textContent = runs.length ? 'Select at least one run to draw the comparison.' : '';
      return;
    }
    notice.textContent = 'The comparison chart is unavailable. Use the table above.';
    this.renderFigure('history-chart', 'history-chart-notice', historyFigure(selected));
  }

  async renderFigure(id, noticeId, figure) {
    const chart = this.root.querySelector(`#${id}`); const notice = this.root.querySelector(`#${noticeId}`);
    const version = (this.versions.get(id) ?? 0) + 1; this.versions.set(id, version);
    try {
      if (!globalThis.Plotly || !figure) throw new Error('Figure unavailable');
      chart.hidden = false; notice.hidden = true;
      await globalThis.Plotly.react(chart, figure.data, figure.layout, { responsive: true, displaylogo: false });
    } catch {
      if (version !== this.versions.get(id)) return;
      chart.hidden = true; notice.hidden = false;
    }
  }
}
