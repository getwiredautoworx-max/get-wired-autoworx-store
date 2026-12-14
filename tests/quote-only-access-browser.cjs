const assert = require('node:assert/strict');
const path = require('node:path');
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');

const ids = ['gwQuoteStatus', 'gwQuoteList', 'gwQuoteDetail'];
async function verify(browser, role, width) {
  const page = await browser.newPage({ viewport: { width, height: 900 } });
  const isOwner = role === 'owner';
  const listing = isOwner ? 'owner_quotes' : 'customer_quotes';
  const detail = isOwner ? 'owner_detail' : 'read';
  const requests = [];
  let authorised = true;
  await page.addInitScript(() => sessionStorage.setItem('gw_customer_access_token', 'mock-only'));
  await page.route('**/*', async route => {
    const url = new URL(route.request().url());
    if (url.hostname === 'quote.test') {
      if (url.pathname === '/assets/gw-quotation-catalogue.json') return route.fulfill({
        json: Array.from({ length: 3726 }, (_, i) => ({ public_sku: 'GW-' + String(i).padStart(8, '0'), name: `Part ${i}` })),
      });
      if (url.pathname.startsWith('/assets/quotation-')) return route.fulfill({
        path: path.join(__dirname, '..', url.pathname), contentType: 'text/javascript',
      });
      return route.fulfill({ contentType: 'text/html', body:
        `<main id="gwQuoteApp" data-role="${role}" data-mode="live">
          ${ids.map(id => `<div id="${id}"></div>`).join('')}
          <button id="gwQuoteRefresh">Refresh</button>
          <div id="gwBasketRows"></div><div id="gwBasketCount"></div>
          <input id="gwQuoteSearch"><div id="gwQuoteResults"></div>
          <button id="gwCreateEnquiry">Request</button>
          </main><script type="module" src="/assets/quotation-ui.js"></script>`,
      });
    }
    assert.equal(url.hostname, 'ojytykqpvonxvepprgbh.supabase.co');
    assert.equal(url.pathname, '/functions/v1/basket-quote-only');
    if (route.request().method() === 'OPTIONS') return route.fulfill({
      status: 204,
      headers: {
        'access-control-allow-origin': '*',
        'access-control-allow-methods': 'POST, OPTIONS',
        'access-control-allow-headers': 'authorization, apikey, content-type',
      },
    });
    const body = route.request().postDataJSON();
    assert.equal(route.request().headers().authorization, 'Bearer mock-only');
    requests.push(body.action);
    const headers = { 'access-control-allow-origin': '*' };
    if (!authorised || body.request_id === 'denied-quote') return route.fulfill({ status: 403, headers, json: {} });
    if (body.action === listing) return route.fulfill({ headers, json: { items:
      ['first-quote', 'denied-quote'].map(request_id => ({ request_id, customer_name: request_id, status: 'SENT', revision: 1 })),
    } });
    assert.equal(body.action, detail);
    return route.fulfill({ headers, json: {
      request_id: body.request_id, status: 'SENT', revision: 1,
      lines: [{ line_id: 'fixture', product_name: 'Private quote detail', sku: 'GW-00000001',
        requested_quantity: 1, confirmed_quantity: 0, unit_price: null }],
    } });
  });
  try {
    await page.goto('http://quote.test/');
    await page.getByRole('button', { name: 'VIEW' }).first().click();
    await page.getByText('Private quote detail').waitFor();
    if (isOwner) assert.equal(await page.getByRole('spinbutton', { name: /verified unit price/i }).isDisabled(), true);
    if (!isOwner) await page.getByText('Unavailable', { exact: true }).waitFor();
    await page.getByRole('button', { name: 'VIEW' }).last().click();
    await page.getByText('Not authorized.', { exact: true }).waitFor();
    assert.equal(await page.getByText('Private quote detail').count(), 0);
    await page.getByRole('button', { name: 'VIEW' }).first().click();
    await page.getByText('Private quote detail').waitFor();
    authorised = false;
    await page.getByRole('button', { name: 'Refresh' }).click();
    await page.waitForFunction(() => document.querySelector('#gwQuoteList').textContent === '');
    assert.equal(await page.getByText('Private quote detail').count(), 0);
    assert.deepEqual(requests, [listing, detail, detail, detail, listing]);
    console.log(`QUOTE_ONLY_ACCESS_BROWSER_PASS ${role} ${width}px`);
  } finally {
    await page.close();
  }
}
(async () => {
  const browser = await chromium.launch({ executablePath: process.env.CHROMIUM_PATH });
  try {
    for (const role of ['customer', 'owner']) {
      for (const width of [390, 1440]) await verify(browser, role, width);
    }
  } finally {
    await browser.close();
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
