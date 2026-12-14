import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { setTimeout as delay } from 'node:timers/promises';
import { chromium } from 'playwright';

const base = (process.env.TEST_BASE || 'http://127.0.0.1:8766').replace(/\/$/, '');
const review = JSON.parse(readFileSync('stocked-a10-packaging-review.json', 'utf8'));
const expected = ['GWST-017', 'GWST-023', 'GWST-056', 'GWST-094', 'GWST-110', 'GWST-113'];
const held = Object.entries(review.held);
assert.match(review.commit, /^[0-9a-f]{40}$/);
assert.deepEqual(held.map(([reference]) => reference).sort(), expected);
assert.deepEqual([review.products, review.asc, review.audio], [5122, 4503, 619]);
const identities = held.flatMap(([reference, row]) => [reference, row.canonical]);
assert.equal(new Set(identities).size, expected.length * 2);
for (const [reference, { path, canonical }] of held) {
  assert.match(canonical, /^GW-[0-9A-F]{8}$/);
  assert.equal(path, 'assets/new-parts/' + reference + '.webp');
}

const releaseUrl = path => base + '/' + path + '?verify=' + review.commit;
const addUrl = sku => base + '/quotation-basket.html?add=' + encodeURIComponent(sku);

async function currentMarker(request) {
  let actual;
  for (let attempt = 0; attempt < 12; attempt++) {
    const result = await request.get(releaseUrl('qa-build-result.json'));
    if (result.ok() && /json/i.test(result.headers()['content-type'] || '')) {
      actual = await result.json();
      if (actual.commit === review.commit) return actual;
    }
    if (attempt < 11) await delay(5000);
  }
  assert.fail('Expected build ' + review.commit + ', last observed ' + (actual?.commit ?? 'none'));
}

async function publishedJson(request, name) {
  const response = await request.get(releaseUrl(name));
  assert.ok(response.ok(), name + ': HTTP ' + response.status());
  return response.json();
}

function assertRemoved(value, scope) {
  const text = typeof value === 'string' ? value : JSON.stringify(value);
  for (const id of identities) assert.ok(!text.includes(id), scope + ' exposes ' + id);
  for (const [, { path }] of held) assert.ok(!text.includes(path), scope + ' exposes ' + path);
}

function hasImageSignature(bytes) {
  const lead = bytes.subarray(0, 12);
  return lead.subarray(0, 8).equals(Buffer.from([137, 80, 78, 71, 13, 10, 26, 10])) ||
    (lead[0] === 0xff && lead[1] === 0xd8) ||
    lead.toString('ascii', 0, 3) === 'GIF' ||
    (lead.toString('ascii', 0, 4) === 'RIFF' && lead.toString('ascii', 8, 12) === 'WEBP');
}

async function catalogueChecks(browser) {
  const context = await browser.newContext({ extraHTTPHeaders: { 'Cache-Control': 'no-cache' } });
  try {
    const request = context.request;
    const marker = await currentMarker(request);
    assert.equal(marker.dec12_expansion.total, review.products);
    assert.equal(marker.new_parts.review_records, review.asc);
    assert.equal(marker.new_parts.total_native_products, review.products);
    assert.equal(marker.quote_review.canonical_products, review.products);
    assert.deepEqual([...marker.ordered_a10_packaging_holds.held].sort(), expected);

    const [parts, audio, quotes, categories] = await Promise.all([
      publishedJson(request, 'assets/new-parts-review.json'),
      publishedJson(request, 'assets/audio-catalogue-primary-preview.json'),
      publishedJson(request, 'assets/gw-quotation-catalogue.json'),
      publishedJson(request, 'assets/category-tree.json'),
    ]);
    assert.equal(parts.records.length, review.asc);
    assert.equal(audio.records.length, review.audio);
    assert.equal(quotes.length, review.products);
    assert.equal(new Set(quotes.map(row => row.public_sku)).size, review.products);
    for (const [label, value] of Object.entries({ parts, audio, quotes, categories })) {
      assertRemoved(value, label);
    }
    if ('promotions' in review) {
      assert.equal(parts.records.filter(row => row.promotion === 'Festive Opening Deals').length, review.promotions);
    }
    for (const [, { path }] of held) {
      const response = await request.get(releaseUrl(path));
      const type = response.headers()['content-type'] || '';
      const body = await response.body();
      assert.ok(!/^image\//i.test(type) && !hasImageSignature(body), 'Held photo is served: ' + path);
      // Cloudflare may route an unknown URL to the HTML shell instead of returning 404.
      assert.ok([404, 410].includes(response.status()) ||
        (response.status() === 200 && /^text\/html/i.test(type) && /<(?:!doctype|html)\b/i.test(body.toString('utf8', 0, 512))),
      'Unexpected response for held photo ' + path + ': ' + response.status() + ' ' + type);
    }

    const controlReference = 'GWST-007';
    const control = parts.records.find(row => row.publicSku === controlReference);
    const controlQuote = quotes.find(row => row.reference === controlReference);
    const secondQuote = quotes.find(row => row.reference === 'GWST-030');
    assert.ok(control && controlQuote && secondQuote, 'Retained A10 controls must remain listed');
    assert.equal(control.imageUrl, 'assets/new-parts/' + controlReference + '.webp');
    assert.match(controlQuote.public_sku, /^GW-[0-9A-F]{8}$/);
    assert.match(secondQuote.public_sku, /^GW-[0-9A-F]{8}$/);
    return { controlReference, control, controlQuote, secondQuote };
  } finally {
    await context.close();
  }
}

async function assertRetainedPhoto(page, path) {
  const modal = page.locator('#productModal.open');
  await modal.waitFor();
  const photo = await modal.locator('#detailContent .detailImg img').first().evaluate(async image => {
    await image.decode();
    const frame = image.closest('.detailImg');
    const bounds = image.getBoundingClientRect();
    const outer = frame.getBoundingClientRect();
    return {
      path: new URL(image.currentSrc).pathname,
      pixels: [image.naturalWidth, image.naturalHeight],
      objectFit: getComputedStyle(image).objectFit,
      inside: bounds.width > 0 && bounds.height > 0 && bounds.left >= outer.left - 1 &&
        bounds.right <= outer.right + 1 && bounds.top >= outer.top - 1 && bounds.bottom <= outer.bottom + 1,
    };
  });
  assert.deepEqual(photo, { path: '/' + path, pixels: [800, 800], objectFit: 'contain', inside: true });
}

const basketKey = 'gw_demo_basket_v1';
const requestKey = 'gw_demo_request_key';
const oldRequest = '25968469-33e7-4dc4-9391-ca459bd2a829';

async function basketState(page) {
  return page.evaluate(({ basketKey, requestKey }) => ({
    rows: JSON.parse(sessionStorage.getItem(basketKey) || '[]'),
    request: sessionStorage.getItem(requestKey),
  }), { basketKey, requestKey });
}

async function basketReady(page) {
  await page.locator('#gwQuoteList').getByText('No quotations yet.').waitFor();
}

async function runViewport(browser, width, { controlReference, control, controlQuote, secondQuote }) {
  const context = await browser.newContext({ viewport: { width, height: 900 }, serviceWorkers: 'block' });
  const errors = [];
  const writeAttempts = [];
  try {
    await context.route('**/*', route => {
      const request = route.request();
      if (!['GET', 'HEAD', 'OPTIONS'].includes(request.method())) {
        writeAttempts.push({ method: request.method(), path: new URL(request.url()).pathname });
        return route.abort('blockedbyclient');
      }
      if (new URL(request.url()).hostname.endsWith('.supabase.co')) {
        return route.fulfill({ json: [] });
      }
      return route.continue();
    });
    const page = await context.newPage();
    page.on('pageerror', error => errors.push(String(error)));

    await page.goto(base + '/index-new.html?ownerPreview=1', { waitUntil: 'domcontentloaded' });
    await page.waitForFunction(n => window.gwProducts?.length === n, review.products, { timeout: 60000 });
    const visibleIdentities = await page.evaluate(({ identities, removedPaths }) => window.gwProducts.filter(product =>
      identities.includes(product.public_sku) || identities.includes(product.catalogue_ref) ||
      identities.includes(product.specifications?.['Catalogue reference']) || removedPaths.includes(product.image_url) ||
      removedPaths.includes(product.imageUrl)
    ).map(product => product.public_sku), { identities, removedPaths: held.map(([, row]) => row.path) });
    assert.deepEqual(visibleIdentities, []);

    await page.locator('.gwUnifiedSearch:visible').first().click();
    const query = page.locator('#partSearchQuery');
    const results = page.locator('#partSearchResults');
    for (const id of identities) {
      await query.fill(id);
      assertRemoved(await results.innerText(), 'Storefront results for ' + id);
      assert.equal(await page.locator('#productModal.open').count(), 0);
    }
    await query.fill(controlReference);
    const controlResult = results.locator('.partSearchResult').filter({ hasText: controlReference });
    await controlResult.locator('[data-view-part]').click();
    assert.ok((await page.locator('#productModal.open').innerText()).includes(controlReference));
    await assertRetainedPhoto(page, control.imageUrl);

    // The normal quotation entry rejects both formats for a previously held listing.
    for (const id of identities) {
      const url = await page.evaluate(id => window.gwQuoteHref({ nativePart: true, public_sku: id }), id);
      assert.equal(new URL(url, page.url()).searchParams.has('add'), false, id);
    }
    const linkedControl = await page.evaluate(id => window.gwQuoteHref({ nativePart: true, public_sku: id }), controlReference);
    assert.equal(new URL(linkedControl, page.url()).searchParams.get('add'), controlQuote.public_sku);
    await page.goto(new URL(linkedControl, page.url()).href, { waitUntil: 'domcontentloaded' });
    await basketReady(page);
    await page.locator('#gwBasketRows .gwQuoteRow').first().waitFor();
    assert.ok((await page.locator('#gwBasketRows').innerText()).includes(controlQuote.public_sku));

    // Reproduce a stale valid-shape demo basket saved before the six listings were withheld.
    const retained = [
      { public_sku: controlQuote.public_sku, quantity: 2 },
      { public_sku: secondQuote.public_sku, quantity: 3 },
    ];
    const stale = held.map(([, { canonical }], i) => ({ public_sku: canonical, quantity: i + 1 }));
    await page.evaluate(({ basketKey, requestKey, stored, oldRequest }) => {
      sessionStorage.setItem(basketKey, JSON.stringify(stored));
      sessionStorage.setItem(requestKey, oldRequest);
    }, { basketKey, requestKey, stored: [retained[0], ...stale, retained[1]], oldRequest });
    await page.goto(base + '/quotation-basket.html', { waitUntil: 'domcontentloaded' });
    await basketReady(page);
    assert.deepEqual(await basketState(page), { rows: retained, request: null });
    assert.equal(await page.locator('#gwBasketCount').innerText(), '5');
    assert.equal(await page.locator('#gwBasketRows .gwQuoteRow').count(), 2);
    assertRemoved(await page.locator('#gwBasketRows').innerText(), 'Reconciled quotation basket');

    for (const id of identities) {
      await page.locator('#gwQuoteSearch').fill(id);
      const quoteResults = await page.locator('#gwQuoteResults').innerText();
      assertRemoved(quoteResults, 'Quotation search for ' + id);
      await page.goto(addUrl(id), { waitUntil: 'domcontentloaded' });
      await page.waitForFunction(() =>
        document.getElementById('gwQuoteStatus')?.textContent === 'Product not in reviewed catalogue.'
      );
      await basketReady(page);
      assert.deepEqual(await basketState(page), { rows: retained, request: null });
      assert.equal(new URL(page.url()).searchParams.has('add'), false);
      assertRemoved(await page.locator('#gwBasketRows').innerText(), 'Quotation basket after rejected add');
    }
    assert.deepEqual(errors, [], 'Browser errors');
    assert.deepEqual(writeAttempts, [], 'Preview attempted an HTTP write');
    console.log('ORDERED_A10_PACKAGING_BROWSER_PASS', width);
  } finally {
    await context.close();
  }
}

const browser = await chromium.launch({
  headless: true,
  ...(process.env.CHROMIUM_PATH ? { executablePath: process.env.CHROMIUM_PATH } : {}),
});
try {
  const controls = await catalogueChecks(browser);
  for (const width of [390, 1440]) await runViewport(browser, width, controls);
} finally {
  await browser.close();
}
