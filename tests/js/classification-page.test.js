import test from 'node:test';
import assert from 'node:assert/strict';
import { ClassificationPage } from '../../app/static/js/classification-page.js';
import { ClassificationView } from '../../app/static/js/classification-view.js';

const query = { algorithm: 'baseline', parameters: {}, validation: 'holdout', first_year: 2000, last_year: 2004,
  outcome_first_year: 2015, outcome_last_year: 2019, reduction_threshold_percent: 50, test_size: 0.25,
  random_state: 42, scale: true, imputation: 'median' };
function view() {
  return { reports: [], messages: [], clears: 0, busy: false, histories: [],
    algorithmName() { return 'baseline'; }, readQuery() { return structuredClone(query); },
    clearResults() { this.clears++; }, setBusy(value) { this.busy = value; }, updateValidation() {},
    showStatus(message) { this.messages.push(message); }, renderReport(report) { this.reports.push(report); },
    renderHistory(runs) { this.histories.push(runs.map(run => run.id)); } };
}
function report(name) { return { name, settings: query, sample_count: 20, evaluated_count: 5, metrics: { accuracy: 0.6 } }; }

test('an outdated evaluation cannot become a result or enter run history', async () => {
  const requests = []; const fake = view();
  const page = new ClassificationPage(fake, { evaluateClassification: (_query, signal) => new Promise(resolve => requests.push({ signal, resolve })) });
  page.algorithms = [{ name: 'baseline', parameters: [] }];
  const old = page.evaluate(); const current = page.evaluate();
  assert.equal(requests[0].signal.aborted, true);
  requests[1].resolve(report('current')); await current;
  requests[0].resolve(report('old')); await old;
  assert.deepEqual(fake.reports.map(item => item.name), ['current']);
  assert.deepEqual(page.history.runs.map(run => run.report.name), ['current']); assert.equal(fake.busy, false);
});

test('changing model settings invalidates a request without clearing completed run history', async () => {
  let resolve; const fake = view();
  const page = new ClassificationPage(fake, { evaluateClassification: () => new Promise(done => { resolve = done; }) });
  page.algorithms = [{ name: 'baseline', parameters: [] }]; page.history.add(report('earlier'));
  const request = page.evaluate(); page.invalidate(); resolve(report('stale')); await request;
  assert.equal(fake.reports.length, 0); assert.equal(page.history.runs.length, 1);
  assert.match(fake.messages.at(-1), /Settings changed/);
});

test('failed evaluations never record a run and a corrected request can succeed', async () => {
  const fake = view(); let fail = true;
  const page = new ClassificationPage(fake, { evaluateClassification: async () => {
    if (fail) throw new Error('Each class needs more countries'); return report('success');
  } });
  page.algorithms = [{ name: 'baseline', parameters: [] }];
  await page.evaluate(); assert.equal(page.history.runs.length, 0); assert.equal(fake.busy, false);
  assert.match(fake.messages.at(-1), /Each class needs/);
  fail = false; await page.evaluate(); assert.equal(page.history.runs.length, 1);
  assert.equal(page.history.runs[0].id, 1);
});

test('leave-one-out ignores invalid hidden holdout fields', () => {
  const values = { first_year: '2000', last_year: '2004', outcome_first_year: '2015',
    outcome_last_year: '2019', reduction_threshold_percent: '50', test_size: '', random_state: '-1',
    scale: 'true', imputation: 'median' };
  const view = Object.create(ClassificationView.prototype);
  view.form = { elements: { namedItem: name => ({ value: values[name] }) } };
  view.algorithm = { value: 'baseline' }; view.validation = { value: 'loo' };
  const query = view.readQuery({ parameters: [] });
  assert.equal(query.test_size, 0.25);
  assert.equal(query.random_state, 42);
});

for (const insideDetails of [true, false]) {
  test(`native validation reveals the invalid field ${insideDetails ? 'inside closed settings' : 'outside advanced settings'}`, () => {
    const listeners = new Map(); const messages = []; const details = { open: false };
    const view = Object.create(ClassificationView.prototype);
    view.form = { addEventListener: (name, callback, capture) => listeners.set(name, { callback, capture }) };
    view.root = { querySelector: () => ({ addEventListener() {} }) };
    view.showStatus = (text, error) => messages.push({ text, error });
    view.bind({});
    const listener = listeners.get('invalid');
    assert.ok(listener, 'Native validation occurs before submit, so invalid events need their own handler.');
    assert.equal(listener.capture, true, 'Invalid events do not bubble.');
    listener.callback({ target: { closest: () => insideDetails ? details : null,
      validationMessage: 'Please fill out this field.' } });
    assert.equal(details.open, insideDetails);
    assert.deepEqual(messages, [{ text: 'Please fill out this field.', error: true }]);
  });
}
