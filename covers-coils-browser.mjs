import {chromium} from 'playwright';import assert from 'node:assert/strict';
const base='http://127.0.0.1:8766',browser=await chromium.launch({headless:true});
for(const viewport of [{width:390,height:844},{width:1440,height:900}]){
 const page=await browser.newPage({viewport});
 const parts=(await(await page.request.get(base+'/assets/new-parts-review.json')).json()).records;
 const cats=(await(await page.request.get(base+'/assets/category-tree.json')).json()).categories;
 const mark=(await(await page.request.get(base+'/qa-build-result.json')).json());
 assert.equal(parts.length,mark.new_parts.review_records);
 await page.goto(base+'/owner-preview.html');
 const frame=page.frameLocator('iframe').first();await frame.locator('#categoryGrid .rootCategoryLink').first().waitFor({timeout:30000});
 assert.equal(await frame.locator('body').evaluate(()=>window.gwProducts.length),parts.length+619);
 for(const [name,parent] of [['Ignition Coils','Auto Electrical Spares'],['Seat Covers','Car Care & Accessories'],['Steering Wheel Covers','Car Care & Accessories']]){
  const root=cats.find(c=>c.name===parent&&c.parent_id===null);assert.ok(root,parent);
  const c=cats.find(c=>c.name===name&&c.parent_id===root.id);assert.ok(c,name);
  await page.goto(base+'/preview-category.html?id='+root.id);await page.locator('#grid a.card').first().waitFor({timeout:30000});
  await page.locator('#grid a.card').filter({hasText:name}).first().waitFor();
  await page.goto(base+'/preview-category.html?id='+c.id);await page.locator('#grid a.card').first().waitFor();
  const p=parts.find(x=>x.category===name&&/^GW(?:CS|SC)-/.test(x.publicSku));assert.ok(p,name);
  await page.goto(base+'/index-new.html?ownerPreview=1&category='+encodeURIComponent(p.categoryId)+'#shop');
  await page.locator('article.product[data-id^="owner-parts-"]').first().waitFor({timeout:30000});
  await page.locator('article.product img').first().evaluate(img=>img.decode());
  await page.locator('button.headerPartSearch').click();await page.locator('#partSearchQuery').fill(p.publicSku);
  await page.locator('#partSearchResults [data-view-part]').first().click();await page.locator('#productModal.open').waitFor();
  assert.ok((await page.locator('#detailContent').innerText()).includes(p.publicSku));
  assert.ok((await page.locator('#detailContent').innerText()).includes(p.priceDisplay));
 }
 await page.close();console.log('COVERS_COILS_BROWSER_PASS',viewport.width);
}await browser.close();