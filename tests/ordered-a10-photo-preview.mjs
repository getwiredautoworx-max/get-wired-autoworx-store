import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { chromium } from 'playwright';

const base = (process.env.TEST_BASE || 'http://127.0.0.1:8766').replace(/\/$/, '');
const review = JSON.parse(readFileSync('stocked-photo-corrections.json', 'utf8'));
const browser = await chromium.launch();
try {
  const request = await browser.newContext({ extraHTTPHeaders: { 'Cache-Control': 'no-cache' } });
  let data;
  for (let attempt = 0; attempt < 12; attempt++) {
    const marker = await request.request.get(base + '/qa-build-result.json?verify=' + review.commit);
    if (marker.ok()) {
      data = await marker.json();
      if (data.commit === review.commit) break;
    }
    await new Promise(resolve => setTimeout(resolve, 5000));
  }
  assert.equal(data?.commit, review.commit);
  assert.equal(data.dec12_expansion.total, 5128);
  const basket = await (await request.request.get(base + '/assets/gw-quotation-catalogue.json')).json();
  assert.equal(basket.length, 5128);
  for (const { path, after } of Object.values(review.photos)) {
    const response = await request.request.get(base + '/' + path + '?verify=' + review.commit);
    assert.ok(response.ok(), path);
    assert.equal(createHash('sha256').update(await response.body()).digest('hex'), after);
  }
  await request.close();

  for (const width of [390, 1440]) {
    const page = await browser.newPage({ viewport: { width, height: 900 } });
    const errors = [];
    const writes = [];
    page.on('pageerror', error => errors.push(error.message));
    await page.route('**/*.supabase.co/**', route => {
      if (!['GET', 'HEAD', 'OPTIONS'].includes(route.request().method())) writes.push(route.request().method());
      return route.fulfill({ json: [] });
    });
    await page.goto(base + '/index-new.html?ownerPreview=1', { waitUntil: 'domcontentloaded' });
    await page.waitForFunction(() => window.gwProducts?.length === 5128, null, { timeout: 60000 });
    for (const [reference, { path }] of Object.entries(review.photos)) {
      await page.locator('.gwUnifiedSearch:visible').first().click();
      await page.locator('#partSearchQuery').fill(reference);
      await page.locator('#partSearchResults [data-view-part]').first().click();
      const modal = page.locator('#productModal.open');
      await modal.waitFor();
      assert.ok((await modal.innerText()).includes(reference));
      const photo = await modal.locator('#detailContent .detailImg img').first().evaluate(async image => {
        await image.decode();
        const frame = image.closest('.detailImg');
        const bounds = image.getBoundingClientRect();
        const outer = frame.getBoundingClientRect();
        return {
          path: new URL(image.currentSrc).pathname,
          pixels: [image.naturalWidth, image.naturalHeight],
          background: getComputedStyle(frame).backgroundColor,
          objectFit: getComputedStyle(image).objectFit,
          inside: bounds.width > 0 && bounds.left >= outer.left - 1 && bounds.right <= outer.right + 1 &&
            bounds.top >= outer.top - 1 && bounds.bottom <= outer.bottom + 1,
        };
      });
      assert.deepEqual(photo, { path: '/' + path, pixels: [800, 800], background: 'rgb(255, 255, 255)',
        objectFit: 'contain', inside: true });
      await page.locator('#modalClose').click();
    }
    const quote = basket.find(row => row.reference === Object.keys(review.photos)[0]);
    assert.ok(quote);
    await page.goto(base + '/quotation-basket.html?add=' + encodeURIComponent(quote.public_sku));
    await page.locator('#gwBasketRows .gwQuoteRow').first().waitFor();
    assert.ok((await page.locator('#gwBasketRows').innerText()).includes(quote.public_sku));
    assert.deepEqual(errors, []);
    assert.deepEqual(writes, []);
    await page.close();
    console.log('STOCKED_PHOTO_BROWSER_PASS', width);
  }
} finally {
  await browser.close();
}
