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
 for(const root of roots)assert.equal(await frame.locator('#categoryGrid a[href*="'+root.id+'"]').count(),1,root.name);
 await home.close();
 let cursor=0;const targets=[...new Set([...branches,...leaves])];
 async function worker(){const page=await browser.newPage({viewport});while(cursor<targets.length){const c=targets[cursor++];if(c.nativeBranch){await page.goto(base+'/preview-category.html?id='+encodeURIComponent(c.id));await page.locator('#grid a.card').first().waitFor({timeout:30000});const kids=cats.filter(x=>x.parent_id===c.id&&total(x.id)>0);assert.equal(await page.locator('#grid a.card').count(),kids.length,c.name);}else{await page.goto(base+'/index-new.html?ownerPreview=1&category='+encodeURIComponent(c.id)+'#shop');await page.locator('article.product[data-id^="owner-parts-"]').first().waitFor({timeout:30000});assert.equal(await page.locator('#productCount').innerText(),direct.get(c.id)+' products',c.name);await page.locator('article.product img').first().evaluate(img=>img.decode());}}await page.close();}
 await Promise.all([worker(),worker(),worker()]);
 console.log('CONSOLIDATED_NAVIGATION_PASS',viewport.width,targets.length,roots.length);
}await browser.close();