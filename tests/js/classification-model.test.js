import test from 'node:test';
import assert from 'node:assert/strict';
import { RunHistory, changedSettings, historyFigure, scoreText, validateClassification } from '../../app/static/js/classification-model.js';

const algorithm = { name: 'knn', parameters: [
  { name: 'k', label: 'Neighbours', type: 'integer', minimum: 1, maximum: 25 },
  { name: 'weights', label: 'Weights', type: 'choice', choices: ['uniform', 'distance'] },
] };
const query = { algorithm: 'knn', parameters: { k: 3, weights: 'uniform' }, first_year: 2000, last_year: 2004,
  outcome_first_year: 2015, outcome_last_year: 2019, validation: 'holdout', test_size: 0.25,
  random_state: 42, reduction_threshold_percent: 50, scale: true, imputation: 'median' };

test('classification rejects time leakage and metadata-invalid parameters', () => {
  assert.doesNotThrow(() => validateClassification(query, algorithm));
  assert.throws(() => validateClassification({ ...query, last_year: 2015 }, algorithm), /finish before/);
  for (const parameters of [{ k: 0, weights: 'uniform' }, { k: 2.5, weights: 'uniform' }, { k: 3, weights: 'other' }]) {
    assert.throws(() => validateClassification({ ...query, parameters }, algorithm));
  }
  assert.throws(() => validateClassification({ ...query, reduction_threshold_percent: 0 }, algorithm));
  assert.throws(() => validateClassification({ ...query, test_size: 0.9 }, algorithm));
});

test('classification threshold boundaries match the API and service', () => {
  for (const threshold of [0.001, 50, 100]) {
    assert.doesNotThrow(() => validateClassification({ ...query, reduction_threshold_percent: threshold }, algorithm));
  }
  for (const threshold of [0, 0.0001, 100.001]) {
    assert.throws(() => validateClassification({ ...query, reduction_threshold_percent: threshold }, algorithm), /0.001 and 100/);
  }
});

test('history snapshots results and selection affects only the comparison', () => {
  const history = new RunHistory(); const report = { settings: query, metrics: { accuracy: 0.5 } };
  const first = history.add(report); report.metrics.accuracy = 1;
  const second = history.add(report);
  assert.equal(history.runs[0].report.metrics.accuracy, 0.5);
  history.select(first, false); assert.deepEqual(history.selected().map(item => item.id), [second]);
  history.clear(); assert.deepEqual(history.runs, []); assert.equal(history.add(report), 3);
});

test('settings comparison finds a single tuned parameter and removed algorithm parameters', () => {
  assert.deepEqual(changedSettings(query, { ...query, parameters: { k: 5, weights: 'uniform' } }), ['parameters.k']);
  const changes = changedSettings(query, { ...query, algorithm: 'baseline', parameters: {} });
  assert.deepEqual(changes, ['algorithm', 'parameters.k', 'parameters.weights']);
  assert.deepEqual(changedSettings(undefined, query), []);
});

test('comparison chart preserves undefined metrics as gaps and real zero as zero', () => {
  const figure = historyFigure([{ id: 2, report: { metrics: { accuracy: 0, sensitivity: null, specificity: 1, precision: null, negative_predictive_value: 0.25 } } }]);
  assert.deepEqual(figure.data[0].y, [0]); assert.deepEqual(figure.data[1].y, [null]);
  assert.deepEqual(figure.data[4].y, [25]); assert.equal(scoreText(null), '—'); assert.equal(scoreText(0), '0.0%');
});
