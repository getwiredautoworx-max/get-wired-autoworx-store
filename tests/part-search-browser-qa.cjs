'use strict';

const assert = require('node:assert/strict');
const { chromium } = require('playwright');

const base = process.env.GW_QA_BASE || 'http://127.0.0.1:4173';
const products = [
  {
    id: 'focal',
    name: 'Component Speakers',
    public_sku: 'GW-AB12CD34',
    brand: 'Focal',
    specifications: { Model: 'PS-165' },
    ownerPreviewOnly: true,
    priceDisplay: 'R1 499,00',
    compatible_vehicles: ['Volkswagen Polo 2018', 'Toyota Hilux 2015']
  },
  {
    id: 'title-only',
    name: 'Volkswagen Polo 2018 mounting trim',
    public_sku: 'GW-00000002',
    compatible_vehicles: []
  },
  {
    id: 'split-fitment',
    name: 'Mounting bracket',
    public_sku: 'GW-00000003',
    compatible_vehicles: ['Volkswagen Golf 2018', 'Toyota Corolla 2009']
  }
];

async function run() {
  const browser = await chromium.launch({
    headless: true,
    executablePath: process.env.GW_QA_CHROMIUM
  });
  try {
    for (const width of [390, 1440]) {
      const page = await browser.newPage({ viewport: { width, height: 900 } });
      const errors = [];
      const externalWrites = [];
      page.on('pageerror', error => errors.push(error.message));
      await page.route('**/*', route => {
        const request = route.request();
        if (new URL(request.url()).origin === new URL(base).origin) return route.continue();
        if (!['GET', 'HEAD'].includes(request.method())) externalWrites.push(request.url());
        return route.fulfill({ json: [] });
      });

      await page.goto(base + '/index-new.html?ownerPreview=1#part-search', { waitUntil: 'domcontentloaded' });
      await page.waitForFunction(requireStocked => Array.isArray(window.gwProducts) &&
        (!requireStocked || window.gwProducts.some(product => product.public_sku === 'GWRD-001')),
        process.env.GW_QA_REQUIRE_STOCKED === '1');
      await page.evaluate(fixtures => { window.gwProducts = fixtures; }, products);

      const query = page.getByRole('searchbox', { name: 'Part or vehicle search' });
      const cards = page.locator('#partSearchResults .partSearchResult');
      const vehicleMode = page.getByRole('checkbox', { name: 'Search listed vehicle applications only' });
      const partIds = () => cards.locator('[data-view-part]').evaluateAll(nodes => nodes.map(node => node.dataset.viewPart));

      await query.fill('gw ab12cd34');
      assert.deepEqual(await partIds(), ['focal'], await query.inputValue());
      assert.match(await cards.first().innerText(), /Availability to confirm · R1 499,00/);
      await query.fill('PS165');
      assert.deepEqual(await partIds(), ['focal'], await query.inputValue());
      await query.fill('Focal PS165');
      assert.deepEqual(await partIds(), ['focal'], await query.inputValue());
      await cards.first().getByRole('button', { name: 'View Part' }).click();
      assert.match(await page.locator('#detailContent').innerText(), /PS-165/);
      await page.locator('#modalClose').click();
      await page.evaluate(() => window.openPartSearch());
      await query.fill('Volkswagen Polo 2018');
      assert.deepEqual(await partIds(), ['focal', 'title-only']);
      await vehicleMode.check();
      assert.deepEqual(await partIds(), ['focal'], await query.inputValue());
      assert.match(await cards.first().innerText(), /Listed application: Volkswagen Polo 2018 · Confirm fitment before ordering/);
      await query.fill('Volkswagen Corolla 2018');
      assert.equal(await cards.count(), 0, 'Terms from separate vehicle applications must not combine');
      assert.match(await page.locator('#partSearchResults').innerText(), /Request fitment advice for your vehicle/);
      const overflowing = await page.locator('.partSearchBox').evaluate(box => box.scrollWidth > box.clientWidth);
      assert.equal(overflowing, false, 'Search dialog must fit the viewport');
      await page.getByRole('button', { name: /request this part/i }).click();
      assert.equal(await page.locator('#sourcePartNeeded').inputValue(), 'Please confirm part fitment for Volkswagen Corolla 2018');
      assert.deepEqual(errors, []);
      assert.deepEqual(externalWrites, []);
      await page.close();
      console.log('PART_SEARCH_BROWSER_PASS width=' + width);
    }
  } finally {
    await browser.close();
  }
}

run().catch(error => {
  console.error(error);
  process.exitCode = 1;
});
