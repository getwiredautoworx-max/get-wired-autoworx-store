import {chromium} from 'playwright';import assert from 'node:assert/strict';
const base='http://127.0.0.1:8766';const browser=await chromium.launch({headless:true});
for(const viewport of [{width:390,height:844},{width:1440,height:900}]){
 const page=await browser.newPage({viewport});
 const parts=(await(await page.request.get(base+'/assets/new-parts-review.json')).json()).records;
 const categories=(await(await page.request.get(base+'/assets/category-tree.json')).json()).categories;
 assert.equal(parts.length,2318);assert.equal(new Set(parts.map(p=>p.publicSku)).size,2318);
 const engine=categories.find(c=>c.name==='Engine Spares'&&c.parent_id===null);
 assert.ok(engine);
 const groups=categories.filter(c=>c.parent_id===engine.id&&['Thermostats','Thermostat Housings'].includes(c.name));assert.equal(groups.length,2);
 await page.goto(base+'/owner-preview.html');const frame=page.frameLocator('iframe').first();
 await frame.locator('#categoryGrid a[href*="'+engine.id+'"]').waitFor({timeout:30000});
 assert.equal(await frame.locator('body').evaluate(()=>window.gwProducts.length),2937);
 await page.goto(base+'/preview-category.html?id='+engine.id);
 await page.locator('#grid a.card').first().waitFor({timeout:30000});
 assert.equal(await page.locator('#grid a.card').count(),2);
 for(const [name,n] of [['Thermostats',117],['Thermostat Housings',62]]){
  const g=groups.find(x=>x.name===name);const selected=parts.filter(p=>p.category===name&&/^GW(?:TT|TH)-/.test(p.publicSku));assert.equal(selected.length,n);
  const p=selected[0];
  await page.goto(base+'/preview-category.html?id='+g.id);await page.locator('#grid a.card').first().waitFor();
  await page.goto(base+'/index-new.html?ownerPreview=1&category='+encodeURIComponent(p.categoryId)+'#shop');await page.locator('article.product[data-id^="owner-parts-"]').first().waitFor({timeout:30000});
  assert.equal(await page.locator('#productCount').innerText(),parts.filter(x=>x.categoryId===p.categoryId).length+' products');
  await page.locator('article.product img').first().evaluate(img=>img.decode());
  await page.locator('button.headerPartSearch').click();await page.locator('#partSearchQuery').fill(p.publicSku);
  await page.locator('#partSearchResults [data-view-part]').first().click();await page.locator('#productModal.open').waitFor();
  assert.ok((await page.locator('#detailContent').innerText()).includes(p.publicSku));
  assert.ok((await page.locator('#detailContent').innerText()).includes(p.priceDisplay));
 }
 await page.close();console.log('THERMOSTAT_NATIVE_BROWSER_PASS',viewport.width);
}
await browser.close();
