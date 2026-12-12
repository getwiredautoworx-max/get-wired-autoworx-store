import {chromium} from 'playwright';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
const base=(process.env.TEST_BASE||'http://127.0.0.1:8766').replace(/\/$/,'');
const report=JSON.parse(readFileSync('festive-review.json','utf8'));
const policy=JSON.parse(readFileSync('festive-opening-deals.json','utf8'));
assert.equal(report.count,249);
const browser=await chromium.launch({headless:true});
try{
 const req=await browser.newContext();
 const json=async path=>{const r=await req.request.get(base+'/'+path);assert.equal(r.status(),200,path);return r.json()};
 const marker=await json('qa-build-result.json');
 assert.equal(marker.festive_opening_deals.count,249);assert.equal(marker.festive_opening_deals.preview_only,true);
 const parts=(await json('assets/new-parts-review.json')).records;
 const audio=(await json('assets/audio-catalogue-primary-preview.json')).records;
 const basket=await json('assets/gw-quotation-catalogue.json');
 assert.equal(parts.length,3107);assert.equal(audio.length,619);assert.equal(basket.length,3726);
 assert.equal(new Set(basket.map(p=>p.public_sku)).size,3726);
 assert.equal(parts.filter(p=>p.promotion==='Festive Opening Deals').length,249);
 assert.equal(basket.filter(p=>p.promotion==='Festive Opening Deals').length,249);
 const byRef=new Map(parts.map(p=>[p.publicSku,p])), bySku=new Map(basket.map(p=>[p.public_sku,p]));
 for(const r of report.records){
   const p=byRef.get(r.reference), q=bySku.get(r.public_sku);
   assert.equal(p.categoryId,r.category_id);assert.equal(p.imageUrl,r.image);
   assert.equal(p.promotionPrice,r.price);assert.equal(p.promotionPrice,policy.prices[r.public_sku]);
   assert.match(p.priceDisplay,/^FESTIVE OPENING DEALS \| R.+ incl\. VAT$/);
   assert.equal(q.display_price,r.price*100);assert.equal(q.reference,r.reference);
 }
 // Verify every promoted product image remains byte-identical to the approved baseline.
 for(let i=0;i<report.records.length;i+=12){
   await Promise.all(report.records.slice(i,i+12).map(async r=>{
      const x=await req.request.get(base+'/'+r.image,{timeout:30000});
      assert.equal(x.status(),200,r.reference);
      assert.equal(createHash('sha256').update(await x.body()).digest('hex'),r.image_sha256,r.reference);
   }));
 }
 await req.close();
 for(const width of [390,1440]){
   const page=await browser.newPage({viewport:{width,height:900}});
   const writes=[];
   page.on('request',r=>{if(/supabase\.co/.test(r.url())&&!['GET','HEAD','OPTIONS'].includes(r.method()))writes.push(r.url())});
   await page.route('https://ojytykqpvonxvepprgbh.supabase.co/**',r=>r.fulfill({status:200,contentType:'application/json',body:'[]'}));
   await page.goto(base+'/owner-preview.html',{waitUntil:'domcontentloaded'});
   const f=page.frameLocator('iframe').first();
   await f.locator('#categoryGrid .rootCategoryLink').first().waitFor({timeout:30000});
   assert.equal(await f.locator('#categoryGrid .rootCategoryLink').count(),11);
   assert.equal(await f.locator('body').evaluate(()=>window.gwProducts.length),3726);
   // Direct native category route: the same route used by the approved category browser tests.
   let sample=report.records.find(r=>r.reference.startsWith('GWAF-'));
   assert.ok(sample);
   page.on('pageerror',e=>console.log('FESTIVE_BROWSER_ERROR',String(e)));
   await page.goto(base+'/index-new.html?ownerPreview=1&category='+encodeURIComponent(sample.category_id)+'#shop',{waitUntil:'domcontentloaded'});
   await page.waitForFunction(()=>Array.isArray(window.gwProducts)&&window.gwProducts.length===3726,{},{timeout:30000});
   const model=await page.evaluate(ref=>window.gwProducts.find(p=>p.public_sku===ref),sample.reference);
   assert.ok(model);assert.equal(model.category_id,sample.category_id);assert.equal(model.price,null);
   assert.match(model.priceDisplay,/FESTIVE OPENING DEALS/);
   await page.locator('article.product[data-id^="owner-parts-"]').first().waitFor({timeout:30000}).catch(async e=>{console.log('CATEGORY_DIAGNOSTIC',page.url(),await page.locator('body').innerText().then(x=>x.slice(0,2000)));throw e});
   // The approved shell hides the legacy search field. Verify a genuinely rendered promotional card in the category.
   const badge=page.locator('article.product .gwFestiveBadge:visible').first();
   await badge.waitFor({timeout:15000});
   const ref=await badge.evaluate(el=>el.closest('article.product').dataset.id.replace('owner-parts-',''));
   sample=report.records.find(r=>r.reference===ref);assert.ok(sample);
   const card=page.locator('article.product[data-id="owner-parts-'+sample.reference+'"]');
   await card.waitFor({timeout:10000});
   assert.equal(await card.locator('.gwFestiveBadge').textContent(),'FESTIVE OPENING DEALS');
   const price=await card.locator('[data-product-price],.productPrice').first().innerText();
   assert.ok(price.includes('R'+sample.price.toLocaleString('en-US',{minimumFractionDigits:2,maximumFractionDigits:2})));
   await card.locator('img').first().evaluate(img=>img.decode());
   await page.locator('.gwUnifiedSearch:visible').first().click();
   await page.locator('#partSearchQuery').fill(sample.reference.replaceAll('-',''));
   await page.locator('#partSearchResults [data-view-part]').first().click();
   await page.locator('#productModal.open').waitFor();
   await page.locator('#detailContent .gwFestiveBadge').waitFor({timeout:10000});
   assert.ok((await page.locator('#detailContent').innerText()).includes(sample.reference));
   await page.goto(base+'/quotation-basket.html?add='+encodeURIComponent(sample.public_sku));
   await page.locator('#gwBasketRows .gwQuoteRow').first().waitFor({timeout:30000});
   assert.ok((await page.locator('#gwBasketRows').innerText()).includes('FESTIVE OPENING DEALS'));
   assert.equal(await page.locator('#gwBasketCount').innerText(),'1');
   assert.deepEqual(writes,[]);
   console.log('FESTIVE_CATEGORY_DETAIL_QUOTE_PASS',width,sample.reference);
   await page.close();
 }
 console.log('ALL_FESTIVE_RECORDS_AND_IMAGE_HASHES_PASS',report.count);
}finally{await browser.close()}
