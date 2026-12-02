import test from 'node:test';
import assert from 'node:assert/strict';
import { AnalysisPage } from '../../app/static/js/analysis-page.js';

function view() {
  return { reports: [], messages: [], clears: 0, busy: false,
    readQuery() { return { x_code: 'MCV', y_code: 'MORT', control_code: '', first_year: 2015, last_year: 2019 }; },
    clearResults() { this.clears++; }, setBusy(value) { this.busy = value; },
    showStatus(message) { this.messages.push(message); }, renderReport(report) { this.reports.push(report); } };
}

test('a late statistical response cannot overwrite the latest result when abort is ignored', async () => {
  const requests = []; const fake = view();
  const page = new AnalysisPage(fake, { fetchRelationship: (_query, signal) => new Promise(resolve => requests.push({ signal, resolve })) });
  const old = page.evaluate(); const current = page.evaluate();
  assert.equal(requests[0].signal.aborted, true);
  requests[1].resolve({ sample_size: 20, name: 'current' }); await current;
  requests[0].resolve({ sample_size: 5, name: 'old' }); await old;
  assert.deepEqual(fake.reports.map(item => item.name), ['current']); assert.equal(fake.busy, false);
});

test('editing the form cancels a request and removes previous statistical results', async () => {
  let resolve; const fake = view();
  const page = new AnalysisPage(fake, { fetchRelationship: () => new Promise(done => { resolve = done; }) });
  const request = page.evaluate(); page.invalidate();
  resolve({ sample_size: 20 }); await request;
  assert.equal(fake.reports.length, 0); assert.equal(fake.clears, 2);
  assert.match(fake.messages.at(-1), /Settings changed/);
});

test('invalid input and API errors clear results and leave a useful status', async () => {
  const fake = view(); const page = new AnalysisPage(fake, { fetchRelationship: async () => { throw new Error('Insufficient countries'); } });
  await page.evaluate(); assert.match(fake.messages.at(-1), /Insufficient countries/);
  fake.readQuery = () => ({ x_code: 'MCV', y_code: 'MCV', first_year: 2015, last_year: 2019 });
  await page.evaluate(); assert.match(fake.messages.at(-1), /different indicators/);
  assert.equal(fake.reports.length, 0); assert.equal(fake.busy, false);
});
