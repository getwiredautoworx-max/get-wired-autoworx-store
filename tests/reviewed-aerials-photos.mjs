import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { setTimeout as delay } from 'node:timers/promises';
import { chromium } from 'playwright';

const base = (process.env.TEST_BASE || 'http://127.0.0.1:8766').replace(/\/$/, '');
const review = JSON.parse(readFileSync(process.env.PHOTO_REVIEW || 'stocked-photo-corrections.json', 'utf8'));
const refs = ['GWCA-042', 'GWCA-066'];
const reviewHash = /^[0-9a-f]{64}$/;
assert.match(review.commit, /^[0-9a-f]{40}$/);
assert.equal(review.products, 5122);
assert.deepEqual(Object.keys(review.photos).sort(), refs);
for (const [ref, { path, before, after }] of Object.entries(review.photos)) {
  assert.equal(path, 'assets/new-parts/' + ref + '.webp');
  assert.match(before, reviewHash);
  assert.match(after, reviewHash);
  assert.notEqual(before, after, ref + ' must have recovered photo bytes');
}

const releaseUrl = path => base + '/' + path + '?verify=' + review.commit;
const sha = bytes => createHash('sha256').update(bytes).digest('hex');

async function waitForMarker(request) {
  let actual;
  for (let i = 0; i < 12; i++) {
    const response = await request.get(releaseUrl('qa-build-result.json'), { timeout: 10000 });
    if (response.ok() && /json/i.test(response.headers()['content-type'] || '')) {
      actual = await response.json();
      if (actual.commit === review.commit) return actual;
    }
    if (i < 11) await delay(5000);
  }
  assert.fail('Expected marker ' + review.commit + ', observed ' + (actual?.commit ?? 'none') + ' at ' + base);
}

async function publishedJson(request, path) {
  const response = await request.get(releaseUrl(path));
  assert.ok(response.ok(), path + ' HTTP ' + response.status());
  return response.json();
}

async function verifyRelease(browser) {
  const context = await browser.newContext({ extraHTTPHeaders: { 'Cache-Control': 'no-cache' } });
  try {
    const request = context.request;
    const marker = await waitForMarker(request);
    assert.equal(marker.dec12_expansion.total, review.products);
    assert.equal(marker.quote_review.canonical_products, review.products);
    const [parts, quotes] = await Promise.all([
      publishedJson(request, 'assets/new-parts-review.json'),
      publishedJson(request, 'assets/gw-quotation-catalogue.json'),
    ]);
    assert.equal(parts.records.length, 4503);
    assert.equal(quotes.length, review.products);
    const canonical = new Map();
    for (const [ref, { path, after }] of Object.entries(review.photos)) {
      const part = parts.records.filter(row => row.publicSku === ref);
      const quote = quotes.filter(row => row.reference === ref);
      assert.equal(part.length, 1, ref + ' must map to exactly one listing');
      assert.equal(part[0].imageUrl, path);
      assert.equal(quote.length, 1, ref + ' must map to exactly one quote identity');
      assert.match(quote[0].public_sku, /^GW-[0-9A-F]{8}$/);
      canonical.set(ref, quote[0].public_sku);
      const photo = await request.get(releaseUrl(path));
      assert.ok(photo.ok(), path + ' HTTP ' + photo.status());
      assert.equal(sha(await photo.body()), after, path + ' differs from reviewed photo');
    }
    assert.equal(new Set(canonical.values()).size, refs.length);
    return canonical;
  } finally {
    await context.close();
  }
}

async function verifyDetailPhoto(modal, path) {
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
      inside: bounds.width > 0 && bounds.height > 0 &&
        bounds.left >= outer.left - 1 && bounds.right <= outer.right + 1 &&
        bounds.top >= outer.top - 1 && bounds.bottom <= outer.bottom + 1,
    };
  });
  assert.deepEqual(photo, {
    path: '/' + path,
    pixels: [800, 800],
    background: 'rgb(255, 255, 255)',
    objectFit: 'contain',
    inside: true,
  });
}

async function verifyViewport(browser, width, canonical) {
  const context = await browser.newContext({ viewport: { width, height: 900 }, serviceWorkers: 'block' });
  const errors = [];
  const writes = [];
  try {
    await context.route('**/*', route => {
      const request = route.request();
      const url = new URL(request.url());
      if (!['GET', 'HEAD', 'OPTIONS'].includes(request.method())) {
        writes.push({ path: url.pathname, method: request.method() });
        return route.abort('blockedbyclient');
      }
      if (url.hostname.endsWith('.supabase.co')) return route.fulfill({ json: [] });
      return route.continue();
    });
    const page = await context.newPage();
    page.on('pageerror', error => errors.push(String(error)));
    await page.goto(base + '/index-new.html?ownerPreview=1', { waitUntil: 'domcontentloaded' });
    await page.waitForFunction(count => window.gwProducts?.length === count, review.products, { timeout: 60000 });
    for (const [ref, { path }] of Object.entries(review.photos)) {
      await page.locator('.gwUnifiedSearch:visible').first().click();
      await page.locator('#partSearchQuery').fill(ref);
      await page.locator('#partSearchResults .partSearchResult')
        .filter({ hasText: 'GW SKU: ' + ref }).locator('[data-view-part]').click();
      const modal = page.locator('#productModal.open');
      await modal.waitFor();
      assert.ok((await modal.innerText()).includes(ref), 'Detail opened a different product');
      await verifyDetailPhoto(modal, path);

      const href = await page.evaluate(ref => {
        const product = window.gwProducts.find(item => item.public_sku === ref);
        return window.gwQuoteHref(product);
      }, ref);
      const quoteUrl = new URL(href, page.url());
      assert.equal(quoteUrl.pathname, '/quotation-basket.html');
      assert.equal(quoteUrl.searchParams.get('add'), canonical.get(ref));
      const quotePage = await context.newPage();
      quotePage.on('pageerror', error => errors.push(String(error)));
      try {
        await quotePage.goto(quoteUrl.href, { waitUntil: 'domcontentloaded' });
        const row = quotePage.locator('#gwBasketRows .gwQuoteRow');
        await row.first().waitFor();
        assert.equal(await row.count(), 1);
        assert.ok((await row.innerText()).includes(canonical.get(ref)));
        assert.equal(await quotePage.locator('#gwBasketCount').innerText(), '1');
      } finally {
        await quotePage.close();
      }
      await page.locator('#modalClose').click();
    }
    assert.deepEqual(errors, [], 'Browser errors');
    assert.deepEqual(writes, [], 'Preview attempted an HTTP write');
    console.log('REVIEWED_AERIALS_PHOTO_BROWSER_PASS', width, refs.join(', '));
  } finally {
    await context.close();
  }
}

const browser = await chromium.launch({
  headless: true,
  ...(process.env.CHROMIUM_PATH ? { executablePath: process.env.CHROMIUM_PATH } : {}),
});
try {
  const canonical = await verifyRelease(browser);
  for (const width of [390, 1440]) await verifyViewport(browser, width, canonical);
} finally {
  await browser.close();
}
