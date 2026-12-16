import test from 'node:test';
import assert from 'node:assert/strict';
import { ForecastPage } from '../../app/static/js/forecast-page.js';
import { ForecastView } from '../../app/static/js/forecast-view.js';

const naiveModel = { name: 'naive', explainable: false, parameters: [] };

test('switching back to the naive model clears SHAP and removes forest fields', () => {
  const explainCheckbox = { checked: true };
  const explainOption = {};
  const parameterPanel = { replaceChildren(...fields) { this.fields = fields; } };
  const view = Object.create(ForecastView.prototype);
  view.fields = {
    explain: explainCheckbox,
    indicator_code: { value: 'SH.DYN.MORT' },
    country_iso3: { value: 'ROU' },
    lags: { valueAsNumber: 3 },
  };
  const elements = { '#explain-option': explainOption, '#parameters': parameterPanel };
  view.get = selector => elements[selector] ?? {};

  view.parameters(naiveModel);

  assert.equal(explainOption.hidden, true);
  assert.equal(explainCheckbox.disabled, true);
  assert.equal(explainCheckbox.checked, false);
  assert.deepEqual(parameterPanel.fields, []);
  assert.equal(view.query(naiveModel).explain, false);
});

test('changes invalidate pending forecasts and errors do not keep stale results', async () => {
  const view = {
    init() {},
    parameters() {},
    model: () => 'naive',
    query: () => ({ country_iso3: 'ROU', indicator_code: 'SH.DYN.MORT', lags: 1 }),
    busy(isRunning) { this.isRunning = isRunning; },
    status(message) { this.message = message; },
    clear() { this.result = null; },
    render(report) { this.result = report; },
  };
  const requests = [];
  const api = {
    fetchCountries: () => [],
    fetchIndicators: () => [],
    fetchRegressors: () => [naiveModel],
    evaluateForecast(query, signal) {
      return new Promise(resolve => requests.push({ signal, resolve }));
    },
  };
  const page = new ForecastPage(view, api);
  await page.start();

  const firstRun = page.run();
  page.reset();
  assert.ok(requests[0].signal.aborted);

  const secondRun = page.run();
  const [cancelledRequest, currentRequest] = requests;
  currentRequest.resolve('new');
  await secondRun;
  cancelledRequest.resolve('old');
  await firstRun;
  assert.equal(view.result, 'new');

  api.evaluateForecast = async () => { throw new Error('Missing years'); };
  await page.run();
  assert.equal(view.result, null);
  assert.equal(view.message, 'Missing years');
  assert.equal(view.isRunning, false);
});
