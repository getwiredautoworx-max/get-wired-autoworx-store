import {chromium} from 'playwright';import assert from 'node:assert/strict';import {readFileSync} from 'node:fs';
const base='http://127.0.0.1:8766',report=JSON.parse(readFileSync('consolidated-intake-audit.json')),browser=await chromium.launch({headless:true});
const cats=JSON.parse(readFileSync('stocked-preview/assets/category-tree.json')).categories,parts=JSON.parse(readFileSync('stocked-preview/assets/new-parts-review.json')).records;
const direct=new Map(cats.map(c=>[c.id,c.direct_active_products||0]));const total=id=>(direct.get(id)||0)+cats.filter(c=>c.parent_id===id).reduce((n,c)=>n+total(c.id),0);
const roots=cats.filter(c=>c.parent_id===null&&c.active&&total(c.id)>0);
assert.equal(parts.length,report.asc);assert.equal(roots.reduce((n,c)=>n+total(c.id),0),report.total);
const leaves=cats.filter(c=>parts.some(p=>p.categoryId===c.id)),branches=cats.filter(c=>c.nativeBranch&&total(c.id)>0);
for(const viewport of [{width:390,height:844},{width:1440,height:900}]){
 const home=await browser.newPage({viewport});await home.goto(base+'/owner-preview.html');const frame=home.frameLocator('iframe').first();await frame.locator('#categoryGrid .rootCategoryLink').first().waitFor({timeout:30000});
 assert.equal(await frame.locator('body').evaluate(()=>window.gwProducts.length),report.total);
 assert.equal(await frame.locator('#categoryGrid .rootCategoryLink').count(),roots.length);
 const audioRoot=roots.find(c=>c.id==='1a13bc42-4f54-44f6-9658-36d141b77f4b');assert.ok(audioRoot);
 const descendants=new Set([audioRoot.id]);let growing=true;while(growing){const before=descendants.size;for(const c of cats)if(descendants.has(c.parent_id))descendants.add(c.id);growing=before!==descendants.size;}
 const ascAudio=parts.filter(p=>descendants.has(p.categoryId));const audioPayload=JSON.parse(readFileSync('stocked-preview/assets/audio-catalogue-primary-preview.json')).records;
 assert.equal(audioPayload.length,619);
 assert.equal(total(audioRoot.id),audioPayload.length+ascAudio.length,'Audio root must include native accessory products as well as Planetworld');
 assert.ok(ascAudio.length>0,'Preserve existing ASC audio accessories');
 console.log('AUDIO_ROOT_RECONCILED',total(audioRoot.id),audioPayload.length,ascAudio.length);
 for(const root of roots.filter(c=>c.id!==audioRoot.id))assert.equal(await frame.locator('#categoryGrid a[href*="'+root.id+'"]').count(),1,root.name);
 const audioTile=frame.locator('#categoryGrid .rootCategoryLink').filter({hasText:/car audio|home entertainment|audio.*entertainment/i});
 assert.equal(await audioTile.count(),1,'Exactly one visible audio department tile');
 const audioLink=audioTile.locator('a');assert.equal(await audioLink.count(),1);
 const href=await audioLink.getAttribute('href');assert.ok(href,'Audio route missing');
 const route=new URL(href,base+'/index-new.html');
 assert.equal(route.origin,base);
 assert.ok(route.pathname==='/preview-audio.html'||route.pathname==='/preview-category.html','Unexpected audio destination: '+href);
 console.log('AUDIO_TILE_ROUTE',viewport.width,href);
 const ownerFrame=home.frames().find(f=>new URL(f.url()).pathname==='/index-new.html');assert.ok(ownerFrame);
 await Promise.all([ownerFrame.waitForURL(u=>u.pathname===route.pathname,{timeout:30000}),audioLink.click()]);
 if(route.pathname==='/preview-category.html'){
   assert.equal(new URL(ownerFrame.url()).searchParams.get('id'),audioRoot.id);
   await ownerFrame.locator('#grid a.card').first().waitFor({timeout:30000});
   const car=ownerFrame.locator('#grid a.card').filter({hasText:/car audio/i});assert.ok(await car.count()>0);
   await Promise.all([ownerFrame.waitForURL(u=>u.pathname==='/preview-audio.html',{timeout:30000}),car.first().click()]);
 }
 await ownerFrame.locator('#departments button, #brands button, #components button, .audioProduct').first().waitFor({state:'attached',timeout:30000});
 const audioRows=(await(await home.request.get(base+'/assets/audio-catalogue-primary-preview.json')).json()).records;assert.equal(audioRows.length,619);
 console.log('AUDIO_NAVIGATION_PASS',viewport.width,ownerFrame.url());
 // Test both real customer search entry points against the new release.
 const searchPage=await browser.newPage({viewport});
 await searchPage.goto(base+'/index-new.html?ownerPreview=1');
 await searchPage.locator('article.product').first().waitFor({timeout:30000});
 const sample=parts.find(p=>p.publicSku.startsWith('GWRG-'));assert.ok(sample);
 const compact=sample.publicSku.replaceAll('-','');
 await searchPage.locator('button.headerPartSearch').click();
 await searchPage.locator('#partSearchQuery').fill(compact);
 const result=searchPage.locator('#partSearchResults [data-view-part]');
 await result.first().waitFor({timeout:30000});assert.equal(await result.count(),1);
 await result.first().click();await searchPage.locator('#productModal.open').waitFor();
 assert.ok((await searchPage.locator('#detailContent').innerText()).includes(sample.publicSku));
 await searchPage.goto(base+'/index-new.html?ownerPreview=1');
 await searchPage.locator('article.product').first().waitFor({timeout:30000});
 await searchPage.locator('#searchInput').fill(compact);
 await searchPage.locator('#productCount').getByText('1 products',{exact:true}).waitFor({timeout:10000}).catch(async()=>{await searchPage.waitForFunction(()=>document.getElementById('productCount')?.textContent==='1 products',{},{timeout:10000})});
 assert.ok((await searchPage.locator('#allProductsGrid').innerText()).includes(sample.publicSku));
 await searchPage.close();console.log('SHARED_SEARCH_BROWSER_PASS',viewport.width,sample.publicSku);
 await home.close();
 let cursor=0;const targets=[...new Set([...branches,...leaves])];
 async function worker(){const page=await browser.newPage({viewport});while(cursor<targets.length){const c=targets[cursor++];if(c.nativeBranch){await page.goto(base+'/preview-category.html?id='+encodeURIComponent(c.id));await page.locator('#grid a.card').first().waitFor({timeout:30000});const kids=cats.filter(x=>x.parent_id===c.id&&total(x.id)>0);assert.equal(await page.locator('#grid a.card').count(),kids.length,c.name);}else{await page.goto(base+'/index-new.html?ownerPreview=1&category='+encodeURIComponent(c.id)+'#shop');await page.locator('article.product[data-id^="owner-parts-"]').first().waitFor({timeout:30000});assert.equal(await page.locator('#productCount').innerText(),direct.get(c.id)+' products',c.name);await page.locator('article.product img').first().evaluate(img=>img.decode());}}await page.close();}
 await Promise.all([worker(),worker(),worker()]);
 console.log('CONSOLIDATED_NAVIGATION_PASS',viewport.width,targets.length,roots.length);
}await browser.close();