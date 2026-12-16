// Live checks for the published 20-country pilot. No API responses are mocked.
const { after, before, test } = require('node:test');
const assert = require('node:assert/strict');
const { setTimeout: delay } = require('node:timers/promises');
const { chromium } = require('playwright');

const showBrowser = process.argv.includes('--show');
let browser;

before(async () => {
  browser = await chromium.launch({
    channel: 'chrome',
    headless: !showBrowser,
    slowMo: showBrowser ? 300 : 0,
  });
});

after(async () => {
  await browser?.close();
});

async function openPage(context, path) {
  const page = await browser.newPage({ viewport: { width: 1280, height: 800 } });
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  context.after(async () => {
    await page.close();
    assert.deepEqual(errors, [], 'Unexpected JavaScript errors');
  });
  const response = await page.goto('http://127.0.0.1:8000' + path);
  assert.equal(response.status(), 200);
  return page;
}

async function showResult(element) {
  // Presentation time only. Tests wait for the actual UI elements before checking them.
  if (!showBrowser) return;
  await element.evaluate(node => node.scrollIntoView({ block: 'center' }));
  await delay(3500);
}

test('Forecast rejects six previous years and accepts three after correction', async context => {
  const page = await openPage(context, '/forecast');
  const previousYears = page.locator('[name=lags]');
  const run = page.getByRole('button', { name: 'Run forecast' });
  const requests = [];
  page.on('request', request => {
    if (request.url().endsWith('/api/ml/forecast/evaluations')) requests.push(request);
  });

  await previousYears.fill('6');
  await run.click();
  assert.ok(await previousYears.evaluate(input => input.validity.rangeOverflow));
  assert.equal(requests.length, 0);
  assert.equal(await page.locator('#forecast-results').isVisible(), false);
  await showResult(previousYears);

  await previousYears.fill('3');
  await run.click();
  await page.locator('#forecast-results').waitFor();
  assert.equal(requests.length, 1);
  assert.equal(requests[0].postDataJSON().lags, 3);
  assert.equal(await page.locator('#outlook').innerText(), 'Romania · 2024 forecast: 6.9');
  assert.equal(await page.locator('#country-scores tbody tr').count(), 20);
  await showResult(page.locator('#scores'));
});

test('Forecast shows three SHAP contributions and clears them for the last-value model', async context => {
  const page = await openPage(context, '/forecast');
  const model = page.locator('[name=algorithm]');
  await model.selectOption('forest');
  await page.locator('[name="parameter.min_samples_leaf"]').fill('1');
  await page.getByLabel('Explain the forecast with SHAP').check();
  await page.getByRole('button', { name: 'Run forecast' }).click();
  await page.locator('#waterfall .main-svg').first().waitFor();

  assert.equal(await page.locator('#outlook').innerText(), 'Romania · 2024 forecast: 6.7417');
  const mae = page.locator('#scores tbody tr').filter({ hasText: 'MAE' });
  assert.deepEqual(await mae.locator('td').allTextContents(), ['0.3229', '0.315']);
  assert.deepEqual(await page.locator('#effects tbody th').allTextContents(), ['2023', '2022', '2021']);
  await showResult(page.locator('#waterfall'));

  await model.selectOption('naive');
  assert.equal(await page.locator('#explanation').isVisible(), false);
  assert.equal(await page.locator('[name=explain]').isVisible(), false);
  assert.equal(await page.locator('#parameters input').count(), 0);
  assert.equal(await page.locator('#forecast-results').isVisible(), false);
  await showResult(model);
});

test('Classification reopens collapsed settings when a required year is missing', async context => {
  const page = await openPage(context, '/classification');
  const settings = page.getByText('Periods and preprocessing', { exact: true });
  const firstYear = page.locator('[name=first_year]');
  await settings.click();
  await firstYear.fill('');
  await settings.click();
  assert.equal(await firstYear.isVisible(), false);

  await page.getByRole('button', { name: 'Evaluate model' }).click();
  assert.ok(await firstYear.isVisible());
  assert.ok(await firstYear.evaluate(input => input.validity.valueMissing));
  const validationMessage = await firstYear.evaluate(input => input.validationMessage);
  assert.equal(await page.locator('#classification-status').innerText(), validationMessage);
  assert.equal(await page.locator('#history-table tbody tr').count(), 0);
  await showResult(firstYear);
});

test('Classification compares majority, KNN and SVM on the same 20 countries', async context => {
  const page = await openPage(context, '/classification');
  await page.locator('#classification-validation').selectOption('loo');
  const run = page.getByRole('button', { name: 'Evaluate model' });
  const history = page.locator('#history-table tbody tr');
  const results = page.locator('#classification-predictions tbody th');
  const accuracy = page.locator('#classification-metrics tbody tr').filter({ hasText: 'Accuracy' });
  const cases = [
    { algorithm: 'baseline', accuracy: '75.0%' },
    { algorithm: 'knn', accuracy: '65.0%' },
    { algorithm: 'svm', accuracy: '70.0%' },
  ];

  let baselineCountries;
  for (const [index, model] of cases.entries()) {
    await page.locator('#classification-algorithm').selectOption(model.algorithm);
    if (model.algorithm === 'knn') await page.locator('[name="parameter.k"]').fill('5');
    await run.click();
    await history.nth(index).waitFor();

    const countries = await results.allTextContents();
    if (model.algorithm === 'baseline') baselineCountries = countries;
    assert.equal(new Set(countries).size, 20);
    assert.deepEqual(countries, baselineCountries);
    assert.equal(await accuracy.locator('td').first().innerText(), model.accuracy);
    assert.equal(await history.count(), index + 1);
    await showResult(accuracy);
  }

  await page.locator('#history-chart .main-svg').first().waitFor();
  await showResult(page.locator('#history-table'));
  await page.getByRole('button', { name: 'Clear runs' }).click();
  assert.equal(await page.locator('#run-history').isVisible(), false);
});
