import test from 'node:test';
import assert from 'node:assert/strict';
import { ApiError, evaluateClassification, fetchAlgorithms, fetchCountries, fetchPeriodAverages, fetchRelationship } from '../../app/static/js/api-client.js';

test('encodes regions paths repeated countries and forwards cancellation', async () => {
  const original = globalThis.fetch;
  const calls = [];
  globalThis.fetch = async (url, options) => { calls.push({ url, options }); return Response.json([]); };
  try {
    const signal = new AbortController().signal;
    await fetchCountries('Europe & Central Asia', signal);
    await fetchPeriodAverages({ indicatorCode: 'A/B', firstYear: 2000, lastYear: 2023,
      periodYears: 5, countryIso3s: ['ROU', 'FRA'] }, signal);
    assert.equal(new URL(calls[0].url, 'http://local').searchParams.get('region'), 'Europe & Central Asia');
    assert.match(calls[1].url, /A%2FB/);
    assert.deepEqual(new URL(calls[1].url, 'http://local').searchParams.getAll('country'), ['ROU', 'FRA']);
    assert.equal(calls[1].options.signal, signal);
    assert.equal(calls[1].options.headers.Accept, 'application/json');
  } finally { globalThis.fetch = original; }
});

test('HTTP errors and non-JSON proxy failures become readable ApiErrors', async () => {
  const original = globalThis.fetch;
  try {
    globalThis.fetch = async () => Response.json({ detail: [{ loc: ['query', 'period_years'], msg: 'Invalid period' }] }, { status: 422 });
    await assert.rejects(fetchCountries(''), error => error instanceof ApiError && error.status === 422 && /period_years/.test(error.message));
    globalThis.fetch = async () => new Response('<h1>Unavailable</h1>', { status: 503 });
    await assert.rejects(fetchCountries(''), /Request failed \(503\)/);
  } finally { globalThis.fetch = original; }
});

test('relationship preserves snake_case years and an explicit empty control in the GET query', async () => {
  const original = globalThis.fetch; const calls = [];
  globalThis.fetch = async (url, options) => { calls.push({ url, options }); return Response.json({ sample_size: 20 }); };
  try {
    const signal = new AbortController().signal;
    const result = await fetchRelationship({ x_code: 'VACC/A', y_code: 'MORT', control_code: '', first_year: 2015, last_year: 2019 }, signal);
    const url = new URL(calls[0].url, 'http://local');
    assert.equal(url.pathname, '/api/analysis/relationship');
    assert.deepEqual(Object.fromEntries(url.searchParams), { x_code: 'VACC/A', y_code: 'MORT', control_code: '', first_year: '2015', last_year: '2019' });
    assert.equal(calls[0].options.signal, signal); assert.equal(result.sample_size, 20);
    await fetchAlgorithms(signal);
    assert.equal(calls[1].url, '/api/ml/algorithms'); assert.equal(calls[1].options.signal, signal);
  } finally { globalThis.fetch = original; }
});

test('classification posts numeric parameters as JSON and forwards headers and cancellation', async () => {
  const original = globalThis.fetch; let captured;
  globalThis.fetch = async (url, options) => { captured = { url, options }; return Response.json({ evaluated_count: 5 }); };
  try {
    const signal = new AbortController().signal;
    const query = { algorithm: 'knn', parameters: { k: 3, weights: 'distance' }, validation: 'holdout', scale: false };
    const result = await evaluateClassification(query, signal);
    assert.equal(captured.url, '/api/ml/classification/evaluations');
    assert.equal(captured.options.method, 'POST'); assert.equal(captured.options.signal, signal);
    assert.equal(captured.options.headers['Content-Type'], 'application/json');
    assert.equal(captured.options.headers.Accept, 'application/json');
    assert.deepEqual(JSON.parse(captured.options.body), query); assert.equal(result.evaluated_count, 5);
  } finally { globalThis.fetch = original; }
});

test('classification validation errors retain the HTTP status and parameter detail', async () => {
  const original = globalThis.fetch;
  globalThis.fetch = async () => Response.json({ detail: [{ loc: ['body', 'parameters', 'k'], msg: 'Must fit every training fold' }] }, { status: 422 });
  try {
    await assert.rejects(evaluateClassification({ algorithm: 'knn', parameters: { k: 100 } }), error =>
      error instanceof ApiError && error.status === 422 && /k: Must fit every training fold/.test(error.message));
  } finally { globalThis.fetch = original; }
});
