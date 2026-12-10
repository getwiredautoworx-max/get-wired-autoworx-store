import {chromium} from 'playwright';import assert from 'node:assert/strict';
const base='http://127.0.0.1:8766';
const browser=await chromium.launch({headless:true});
for(const viewport of [{width:1440,height:900},{width:390,height:844}]){
 const page=await browser.newPage({viewport});
 const parts=(await(await page.request.get(base+'/assets/new-parts-review.json')).json()).records;
 const tree=(await(await page.request.get(base+'/assets/category-tree.json')).json()).categories;
 const audio=(await(await page.request.get(base+'/assets/audio-catalogue-primary-preview.json')).json()).records;
 const marker=(await(await page.request.get(base+'/qa-build-result.json')).json()).new_parts;assert.equal(parts.length,marker.review_records);assert.equal(audio.length,619);
 assert.equal(new Set(parts.map(p=>p.publicSku)).size,parts.length);
 assert.ok(parts.every(p=>p.priceDisplay==='Price On Request due to Limited Stock and Availability'&&p.imageUrl&&!('supplierSku' in p)));
 assert.ok(!parts.some(p=>['GWCM-108','GWAF-187','GWSW-027','GWSW-102'].includes(p.publicSku)));
 await page.goto(base+'/owner-preview.html');
 const frame=page.frameLocator('iframe').first();
 await frame.locator('#categoryGrid a[href*="owner-workshop-tools"]').waitFor({timeout:30000});
 assert.equal(await frame.locator('#categoryGrid .rootCategoryLink').count(),7);
 assert.equal(await frame.locator('body').evaluate(()=>window.gwProducts.length),parts.length+619);
 for(const p of parts.filter((x,i,arr)=>arr.findIndex(y=>y.category===x.category)===i)){
   await page.goto(base+'/index-new.html?ownerPreview=1');
   await page.locator('article.product').first().waitFor({timeout:30000});
   await page.locator('button.headerPartSearch').click();
   await page.locator('#partSearchQuery').fill(p.publicSku);
   await page.locator('#partSearchResults [data-view-part]').first().click();
   await page.locator('#productModal.open').waitFor();
   assert.ok((await page.locator('#detailContent').innerText()).includes(p.publicSku));
   assert.ok((await page.locator('#detailContent').innerText()).includes(p.priceDisplay));
   await page.goto(base+'/index-new.html?ownerPreview=1&category='+encodeURIComponent(p.categoryId)+'#shop');
   await page.locator('article.product[data-id^="owner-parts-"]').first().waitFor({timeout:30000});
   assert.equal(await page.locator('#productCount').innerText(),parts.filter(x=>x.categoryId===p.categoryId).length+' products');
   await page.locator('article.product img').first().evaluate(img=>img.decode());
 }
 const hasProducts=id=>tree.some(x=>x.id===id&&x.direct_active_products>0)||tree.some(x=>x.parent_id===id&&hasProducts(x.id));
 for(const c of tree.filter(c=>c.nativeBranch)){
   await page.goto(base+'/preview-category.html?id='+c.id);
   await page.locator('#grid a.card').first().waitFor({timeout:30000});
   assert.equal(await page.locator('#grid a.card').count(),tree.filter(x=>x.parent_id===c.id&&hasProducts(x.id)).length,c.name);
 }
 for(const id of ['owner-marine','owner-trailer-towing']){await page.goto(base+'/preview-category.html?id='+id);await page.locator('#grid a.card').first().waitFor();assert.equal(await page.locator('#grid a.card').count(),tree.filter(x=>x.parent_id===id&&x.direct_active_products>0).length);}
 await page.close();
 console.log('ASC_NATIVE_BROWSER_PASS',viewport.width,parts.length+619);
}
await browser.close();
