// Draws a round in the inbox page at phone width and joins the steps into one picture, with no server and no network.
// node shots.cjs <round.json> <inbox.html> <out.png>
const { chromium } = require('playwright');
const fs = require('fs');
const ROW = 7;
const TALL = 1500; // A long step goes on in the next column, so the picture stays readable.
const [, , round, inbox, out] = process.argv;
(async () => {
  const doc = JSON.parse(fs.readFileSync(round, 'utf8'));
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 390, height: 800 } });
  const errors = [];
  page.on('pageerror', (e) => errors.push(e.message));
  await page.route('**/*', (r) => (r.request().url() === 'http://x/'
    ? r.fulfill({ contentType: 'text/html', body: '<!DOCTYPE html><meta charset="utf-8">' + fs.readFileSync(inbox, 'utf8') }) : r.abort()));
  await page.addInitScript((d) => {
    const collection = (n) => ({
      get: async () => ({ docs: n === 'rounds' ? [{ id: d.config.round, data: () => d }] : [] }),
      doc: () => ({ set: async () => {} }),
    });
    window.claude = { use: async () => ({ collection }) };
  }, doc);
  await page.goto('http://x/');
  const steps = [];
  let wide = 0;
  await page.waitForTimeout(400);
  for (let i = 0; i < 14; i++) {
    wide = Math.max(wide, await page.evaluate(() => document.documentElement.scrollWidth));
    const high = await page.evaluate(() => document.documentElement.scrollHeight);
    await page.setViewportSize({ width: 390, height: high }); // The whole step, with its buttons at the bottom.
    await page.evaluate(() => scrollTo(0, 0));
    steps.push({ high, shot: (await page.screenshot()).toString('base64') });
    await page.setViewportSize({ width: 390, height: 800 });
    const next = page.getByRole('button', { name: /^(Next|Start)/ }).last();
    if (!await next.count() || !await next.isEnabled()) break;
    await next.click();
    await page.waitForTimeout(120);
  }
  const slices = steps.flatMap(({ high, shot }) => Array.from({ length: Math.ceil(high / TALL) }, (_, i) =>
    `<div style="height:${Math.min(TALL, high - i * TALL)}px;overflow:hidden"><img src="data:image/png;base64,${shot}" `
    + `style="display:block;margin-top:${-i * TALL}px"></div>`));
  const sheet = await browser.newPage({ viewport: { width: 400 * Math.min(slices.length, ROW), height: 800 } });
  await sheet.setContent(`<body style="margin:0;display:flex;flex-wrap:wrap;gap:10px;align-items:flex-start;background:#888">${slices.join('')}`);
  await sheet.waitForTimeout(200);
  await sheet.screenshot({ path: out, fullPage: true });
  await browser.close();
  console.log(`${steps.length} steps, widest ${wide} of 390 px${errors.length ? ', ERRORS ' + errors.join('; ') : ''}`);
  process.exit(errors.length || wide > 390 || steps.length < doc.config.sections.length ? 1 : 0);
})();
