import assert from 'node:assert/strict';
import { chromium } from 'playwright';

const base = process.env.STORE_TEST_URL || 'http://127.0.0.1:8766';
const browser = await chromium.launch({
  executablePath: process.env.CHROMIUM_PATH || undefined,
});
try {
  for (const width of [1440, 390]) {
    const page = await browser.newPage({ viewport: { width, height: 900 } });
    const read = async path => {
      const response = await page.request.get(new URL(path, base).href);
      assert.ok(response.ok(), path);
      return response.json();
    };
    const { records: parts } = await read('/assets/new-parts-review.json');
    const { records: audio } = await read('/assets/audio-catalogue-primary-preview.json');
    const { categories } = await read('/assets/category-tree.json');
    const collections = await read('/assets/asc-collections.json');
    const marker = await read('/qa-build-result.json');
    assert.equal(parts.length, marker.new_parts.review_records);
    assert.equal(audio.length, 619);
    assert.equal(new Set(parts.map(row => row.publicSku)).size, parts.length);
    assert.ok(parts.every(row => row.priceDisplay === 'Price On Request due to Limited Stock and Availability'));
    assert.ok(!parts.some(row => ['GWSC-060', 'GWRG-152', 'GWRG-125', 'GWCM-108'].includes(row.publicSku)));
    const byId = new Map(categories.map(category => [category.id, category]));
    for (const name of ['Seat Covers', 'Steering Wheel Covers', 'Thermostats', 'Thermostat Housings']) {
      const category = categories.find(row => row.name === name && byId.has(row.parent_id));
      assert.ok(category, name);
      const parent = byId.get(category.parent_id);
      assert.equal(parent.name, name.endsWith('Covers') ? 'Car Care & Accessories' : 'Engine Spares');
      await page.goto(base + '/preview-category.html?id=' + encodeURIComponent(category.id));
      await page.locator('#grid a.card').first().waitFor();
    }
    for (const [name, ids] of Object.entries(collections)) {
      await page.goto(base + '/index-new.html?ownerPreview=1&collection=' + encodeURIComponent(name) + '#shop');
      await page.waitForFunction(label => document.querySelector('#shop .sectionTitle h2')?.textContent === label, name);
      assert.equal(await page.locator('#productCount').innerText(), ids.length + ' products');
    }
    const part = parts.find(row => row.publicSku === 'GWRD-001');
    assert.ok(part);
    await page.goto(base + '/index-new.html?ownerPreview=1');
    await page.locator('article.product').first().waitFor();
    await page.locator('button.headerPartSearch').click();
    await page.locator('#partSearchQuery').fill(part.publicSku);
    await page.locator('#partSearchResults [data-view-part]').first().click();
    await page.locator('#productModal.open').waitFor();
    assert.match(await page.locator('#detailContent').innerText(), /GWRD-001/);
    assert.ok((await page.locator('#detailContent').innerText()).includes(part.priceDisplay));
    assert.ok(await page.locator('#detailBuy').isDisabled());
    await page.locator('#detailMainImg').evaluate(image => image.decode());
    console.log('ASC_WORKING_STORE_BROWSER_PASS', width, parts.length + audio.length);
    await page.close();
  }
} finally {
  await browser.close();
}
