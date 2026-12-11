import {chromium} from 'playwright';import assert from 'node:assert/strict';
const base=process.env.TEST_BASE||'http://127.0.0.1:8766';const browser=await chromium.launch({headless:true});
try{for(const width of [390,1440]){for(const blocked of [false,true]){
const page=await browser.newPage({viewport:{width,height:900}});if(blocked)await page.route('**/assets/new-parts-review.json*',r=>r.abort());
await page.goto(base+'/owner-preview',{waitUntil:'domcontentloaded'}).catch(async()=>page.goto(base+'/owner-preview.html',{waitUntil:'domcontentloaded'}));
if(!(await page.locator('iframe').count()))await page.goto(base+'/owner-preview.html',{waitUntil:'domcontentloaded'});
const frame=page.frameLocator('iframe').first();const tiles=frame.locator('#categoryGrid .rootCategoryLink');await tiles.first().waitFor({timeout:30000});
assert.equal(await tiles.count(),11);for(const tile of await tiles.all()){assert.ok(await tile.isVisible());assert.ok(await tile.locator('a').getAttribute('href'));await tile.scrollIntoViewIfNeeded();}
if(blocked){await frame.getByText('Product listings could not load.',{exact:false}).waitFor({timeout:30000});assert.equal(await tiles.count(),11);}
else{await page.waitForFunction(()=>document.querySelector('iframe')?.contentWindow?.gwProducts?.length===3726,{},{timeout:45000});const names=await tiles.locator('b').allTextContents();assert.ok(names.includes('Auto Electrical Spares'));assert.ok(names.includes('Hardware & Fasteners'));const auto=tiles.filter({hasText:'Auto Electrical Spares'}).locator('a');await auto.click();await frame.locator('#grid a.card').first().waitFor({timeout:30000});}
console.log('CATEGORY_VISIBILITY_PASS',width,blocked?'FAILED_PRODUCT_FETCH':'NORMAL',11);await page.close()
}}}finally{await browser.close()}
