import test from 'node:test';
import assert from 'node:assert/strict';
import { validateForecast, verdict, formatValue } from '../../app/static/js/forecast-model.js';
import { evaluateForecast, fetchRegressors } from '../../app/static/js/api-client.js';

test('forecast limits come from the regressor description', () => {
  const forestModel = { parameters: [{ name: 'trees', label: 'Trees', type: 'integer', minimum: 10 }] };
  const query = { indicator_code: 'SH.DYN.MORT', country_iso3: 'ROU', lags: 1, parameters: { trees: 10 } };
  validateForecast(query, forestModel);
  assert.throws(() => validateForecast({ ...query, lags: 6 }, forestModel), /years/);
  assert.throws(() => validateForecast({ ...query, parameters: { trees: 9 } }, forestModel), /trees/);
});

test('smaller MAE wins and undefined scores stay distinct from zero', () => {
  const compare = mae => verdict({
    settings: { algorithm: 'forest' },
    metrics: { mae },
    baseline: { mae: 3 },
    indicator: { unit: 'per 1,000' },
  });
  assert.match(compare(2), /lower by 1 per 1,000/);
  assert.match(compare(4), /higher by 1 per 1,000/);
  assert.match(compare(2.99999), /lower by less than 0.0001/);
  assert.match(compare(3.00001), /higher by less than 0.0001/);
  assert.match(compare(3), /same/);
  assert.equal(formatValue(null), '—');
  assert.equal(formatValue(0), '0');
});

test('forecast requests preserve signal and numeric settings', async context => {
  const calls = [];
  context.mock.method(globalThis, 'fetch', async (url, options) => {
    calls.push({ url, options });
    return Response.json([]);
  });
  const signal = new AbortController().signal;
  await fetchRegressors(signal);
  await evaluateForecast({ lags: 3 }, signal);
  const [regressorsRequest, forecastRequest] = calls;
  assert.equal(regressorsRequest.url, '/api/ml/regressors');
  assert.equal(forecastRequest.url, '/api/ml/forecast/evaluations');
  assert.deepEqual(JSON.parse(forecastRequest.options.body), { lags: 3 });
  assert.equal(forecastRequest.options.signal, signal);
});
