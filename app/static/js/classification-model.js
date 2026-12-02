/** Validation and in-memory experiment history. No browser storage or network. */
import { validateYears } from './period-averages-model.js';

export const METRICS = [
  { key: 'accuracy', label: 'Accuracy', explanation: 'Correct predictions among all evaluated countries.' },
  { key: 'sensitivity', label: 'Sensitivity', explanation: 'Among countries that reached the threshold, the share predicted as class 1.' },
  { key: 'specificity', label: 'Specificity', explanation: 'Among countries below the threshold, the share predicted as class 0.' },
  { key: 'precision', label: 'Precision (PPV)', explanation: 'Among class 1 predictions, the share that actually reached the threshold.' },
  { key: 'negative_predictive_value', label: 'Negative predictive value', explanation: 'Among class 0 predictions, the share actually below the threshold.' },
];

export function scoreText(value) {
  return value === null || value === undefined ? '—' : `${(value * 100).toFixed(1)}%`;
}

export function validateClassification(query, algorithm) {
  if (!algorithm) throw new Error('Choose an available algorithm.');
  validateYears(query.first_year, query.last_year);
  validateYears(query.outcome_first_year, query.outcome_last_year);
  if (query.last_year >= query.outcome_first_year) throw new Error('The early period must finish before the outcome period starts.');
  if (!Number.isFinite(query.reduction_threshold_percent) || query.reduction_threshold_percent <= 0 || query.reduction_threshold_percent > 100) {
    throw new Error('Choose a reduction threshold greater than 0 and no greater than 100%.');
  }
  if (!['holdout', 'loo'].includes(query.validation)) throw new Error('Choose holdout or leave-one-out validation.');
  if (query.validation === 'holdout' && (!Number.isFinite(query.test_size) || query.test_size < 0.1 || query.test_size > 0.5)) {
    throw new Error('The holdout test fraction must be between 0.1 and 0.5.');
  }
  if (!Number.isInteger(query.random_state) || query.random_state < 0 || query.random_state > 4294967295) {
    throw new Error('The split seed must be a whole number between 0 and 4294967295.');
  }
  for (const spec of algorithm.parameters) {
    const value = query.parameters[spec.name];
    if (spec.type === 'choice') {
      if (!spec.choices.includes(value)) throw new Error(`Choose a valid ${spec.label.toLowerCase()}.`);
    } else if (!Number.isFinite(value) || (spec.type === 'integer' && !Number.isInteger(value))
      || (spec.minimum !== null && spec.minimum !== undefined && value < spec.minimum)
      || (spec.maximum !== null && spec.maximum !== undefined && value > spec.maximum)) {
      throw new Error(`Enter a valid value for ${spec.label.toLowerCase()}.`);
    }
  }
}

export function flattenSettings(settings) {
  return Object.fromEntries(Object.entries(settings).flatMap(([key, value]) => key === 'parameters'
    ? Object.entries(value).map(([name, parameter]) => [`parameters.${name}`, parameter]) : [[key, value]]));
}

export function changedSettings(previous, current) {
  if (!previous) return [];
  const before = flattenSettings(previous); const after = flattenSettings(current);
  return [...new Set([...Object.keys(before), ...Object.keys(after)])].filter(key => before[key] !== after[key]);
}

export class RunHistory {
  constructor() { this.runs = []; this.nextId = 1; }
  add(report) {
    const run = { id: this.nextId++, report: structuredClone(report), selected: true };
    this.runs.push(run); return run.id;
  }
  select(id, selected) {
    const run = this.runs.find(item => item.id === id);
    if (run) run.selected = selected;
  }
  clear() { this.runs = []; }
  selected() { return this.runs.filter(run => run.selected); }
}

export function historyFigure(runs) {
  return {
    data: METRICS.map((metric, index) => ({
      type: 'bar', name: metric.label, x: runs.map(run => `Run ${run.id}`),
      y: runs.map(run => run.report.metrics[metric.key] === null ? null : run.report.metrics[metric.key] * 100),
      marker: { color: ['#23644e', '#ad5434', '#346d9b', '#806095', '#9a7a1b'][index] },
      hovertemplate: '%{x}: %{y:.1f}%<extra>%{fullData.name}</extra>',
    })),
    layout: { barmode: 'group', margin: { t: 15, r: 15, b: 80, l: 50 },
      paper_bgcolor: 'rgba(0,0,0,0)', plot_bgcolor: 'rgba(0,0,0,0)',
      font: { family: 'Segoe UI, sans-serif', color: '#606d67', size: 12 },
      yaxis: { title: { text: 'Validation score (%)' }, range: [0, 100], gridcolor: '#d9e0d8' },
      xaxis: { title: { text: 'Selected runs' } }, legend: { orientation: 'h', y: -0.3 } },
  };
}
