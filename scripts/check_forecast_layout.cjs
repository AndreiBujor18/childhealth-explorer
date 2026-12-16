// Optional live browser check. Requires Playwright, Chrome and the running pilot app.
const assert = require('node:assert/strict');
const { chromium } = require('playwright');

async function check() {
  const browser = await chromium.launch({ channel: 'chrome', headless: true });
  try {
    const page = await browser.newPage({ viewport: { width: 320, height: 800 } });
    const errors = [];
    page.on('pageerror', error => errors.push(error.message));
    await page.goto('http://127.0.0.1:8000/forecast');
    const run = page.getByRole('button', { name: 'Run forecast' });
    await page.selectOption('[name=algorithm]', 'forest');
    await page.check('[name=explain]');
    await run.click();
    await page.locator('#waterfall .main-svg').first().waitFor();
    await page.getByText('See test results by country').click();
    for (const width of [320, 390, 768, 1280]) {
      await page.setViewportSize({ width, height: 800 });
      await page.waitForFunction(() => [...document.querySelectorAll('.plotly-figure')].every(
        chart => chart.querySelector('.main-svg')?.clientWidth === chart.clientWidth));
      const sizes = await page.evaluate(() => {
        const table = document.querySelector('#scores');
        return { document: document.documentElement.scrollWidth,
          scores: table.scrollWidth, available: table.parentElement.clientWidth };
      });
      assert.equal(sizes.document, width, 'The results must fit the viewport at ' + width);
      assert.ok(sizes.scores <= sizes.available, 'Keep the two scores side by side at ' + width);
    }
    await page.selectOption('[name=algorithm]', 'naive');
    assert.equal(await page.isVisible('#explanation'), false);
    await run.click();
    await page.locator('#forecast-results').waitFor();
    assert.equal(await page.locator('#scores tbody tr').count(), 3);
    assert.deepEqual(errors, []);
    console.log('Forecast layout passed at 320, 390, 768 and 1280 px.');
  } finally {
    await browser.close();
  }
}

check().catch(error => {
  console.error(error);
  process.exitCode = 1;
});
