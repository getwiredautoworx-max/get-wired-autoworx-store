import {chromium} from 'playwright';import assert from 'node:assert/strict';
const base=process.env.TEST_BASE||'http://127.0.0.1:8766',browser=await chromium.launch({headless:true});
try{for(const width of [390,1440]){
 const page=await browser.newPage({viewport:{width,height:900}}),writes=[];
 page.on('request',r=>{if(/supabase\.co/.test(r.url())&&!['GET','HEAD','OPTIONS'].includes(r.method()))writes.push(r.url())});
 page.on('pageerror',e=>console.log('BROWSER_ERROR',String(e)));
 await page.route('https://ojytykqpvonxvepprgbh.supabase.co/**',r=>r.fulfill({status:200,contentType:'application/json',body:'[]'}));
 await page.goto(base+'/owner-preview.html',{waitUntil:'domcontentloaded'});const f=page.frameLocator('iframe').first();
 await f.locator('.gwQuoteLink').waitFor();assert.equal(await f.locator('#categoryGrid .rootCategoryLink').count(),11);
 await f.locator('.gwQuoteLink').click();await f.getByText('Your quotation basket is empty.',{exact:false}).waitFor();
 assert.ok(await f.locator('body').evaluate(b=>b.scrollWidth<=b.clientWidth+4),'mobile overflow');
 await f.locator('#gwQuoteSearch').fill('GWAF-002');await f.getByRole('button',{name:'ADD TO BASKET',exact:true}).first().click();
 await f.locator('#gwBasketRows').getByText('Fuse Plug In 10Amp (100)',{exact:true}).waitFor();
 await f.locator('#gwQuoteSearch').fill('43C104');await f.getByRole('button',{name:'ADD TO BASKET',exact:true}).first().click();
 assert.equal(await f.locator('#gwBasketRows .gwQuoteRow').count(),2);
 await f.locator('#gwBasketRows input[type=number]').first().fill('2');await f.locator('#gwBasketRows input[type=number]').first().press('Tab');
 assert.equal(await f.locator('#gwBasketCount').textContent(),'3');
 await f.locator('#gwCreateEnquiry').click();await f.getByText('Waiting for supplier confirmation.',{exact:true}).waitFor();
 await f.getByRole('link',{name:'OWNER QUOTATIONS DEMO',exact:true}).click();await f.getByText('Preview customer',{exact:true}).waitFor();
 await f.locator('#gwQuoteList button').filter({hasText:/^VIEW$/}).first().click();
 await f.locator('.gwQuoteEdit').first().waitFor();assert.equal(await f.locator('.gwQuoteEdit').count(),2);
 for(let i=0;i<2;i++){const line=f.locator('.gwQuoteEdit').nth(i);await line.locator('input').nth(0).fill(i===0?'1':'0');await line.locator('input').nth(1).fill(i===0?'150.00':'200.00')}
 await f.getByRole('button',{name:'SAVE DEMO QUOTATION',exact:true}).click();await f.getByText('Demo revision 1 saved.',{exact:true}).waitFor();
 await f.getByRole('link',{name:'CUSTOMER BASKET',exact:true}).click();await f.locator('#gwQuoteList small').filter({hasText:/^SENT · Revision 1(?: · 2 lines)?$/}).waitFor();await f.locator('#gwQuoteList button').filter({hasText:/^VIEW$/}).first().click();
 await f.locator('#gwQuoteDetail h2').waitFor({timeout:10000}).catch(async e=>{console.log('DETAIL_DIAGNOSTIC',await f.locator('#gwQuoteApp').innerText(),await f.locator('body').evaluate(()=>({path:location.pathname,demo:sessionStorage.getItem('gw_quote_demo_records_v1')})));throw e});await f.getByText('Unavailable',{exact:true}).waitFor({timeout:10000}).catch(async e=>{console.log('DETAIL_DIAGNOSTIC',await f.locator('#gwQuoteApp').innerText());throw e});await f.locator('.gwQuoteTotal').waitFor();assert.ok((await f.locator('.gwQuoteTotal').innerText()).includes('150'));
 await f.locator('#gwQuoteDetail input[type=number]').first().fill('0');await f.locator('#gwQuoteDetail input[type=number]').first().press('Tab');assert.ok((await f.locator('.gwQuoteTotal').innerText()).includes('0,00')||(await f.locator('.gwQuoteTotal').innerText()).includes('0.00'));
 assert.deepEqual(writes,[],'preview attempted a live write');
 console.log('QUOTATION_BASKET_OWNER_REVISION_CUSTOMER_SELECTION_PREVIEW_PASS',width);await page.close();
}}finally{await browser.close()}
