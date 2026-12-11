import {chromium} from 'playwright';import assert from 'node:assert/strict';import {readFileSync,writeFileSync} from 'node:fs';
const base='http://127.0.0.1:8766',read=n=>JSON.parse(readFileSync('stocked-preview/'+n)),cats=read('assets/category-tree.json').categories,parts=read('assets/new-parts-review.json').records,marker=read('qa-build-result.json');
const by=new Map(cats.map(c=>[c.id,c])),memo=new Map();
function total(c,seen=new Set()){assert(!seen.has(c.id));if(memo.has(c.id))return memo.get(c.id);const next=new Set(seen);next.add(c.id);const n=c.direct_active_products+cats.filter(x=>x.parent_id===c.id).reduce((s,x)=>s+total(x,next),0);memo.set(c.id,n);return n}
const roots=cats.filter(c=>c.parent_id==null&&c.active&&total(c)>0);
const browser=await chromium.launch({headless:true}),checks=[];
for(const viewport of [{width:390,height:844},{width:1440,height:900}]){
 const home=await browser.newPage({viewport});await home.goto(base+'/owner-preview.html');const frame=home.frameLocator('iframe').first();await frame.locator('#categoryGrid .rootCategoryLink').first().waitFor({timeout:30000});
 assert.equal(await frame.locator('body').evaluate(()=>window.gwProducts.length),parts.length+619);
 assert.equal(await frame.locator('#categoryGrid .rootCategoryLink').count(),roots.length);
 for(const c of roots)assert.ok(await frame.locator('#categoryGrid a[href*="'+c.id+'"]').count(),c.name);
 await home.close();
 const targets=cats.filter(c=>c.active&&total(c)>0&&(c.nativeBranch||parts.some(p=>p.categoryId===c.id)||roots.includes(c)&&c.id!=='1a13bc42-4f54-44f6-9658-36d141b77f4b'));
 let i=0;
 async function worker(){const page=await browser.newPage({viewport});while(i<targets.length){const c=targets[i++];try{
 const children=cats.filter(x=>x.parent_id===c.id&&x.active&&total(x)>0);
 if(children.length){await page.goto(base+'/preview-category.html?id='+encodeURIComponent(c.id));await page.locator('#grid a.card').first().waitFor({timeout:15000});assert.equal(await page.locator('#grid a.card').count(),children.length,c.name);}
 else{await page.goto(base+'/index-new.html?ownerPreview=1&category='+encodeURIComponent(c.id)+'#shop');await page.locator('article.product[data-id^="owner-parts-"]').first().waitFor({timeout:15000});assert.equal(await page.locator('#productCount').innerText(),c.direct_active_products+' products');await page.locator('article.product img').first().evaluate(img=>img.decode());}
 checks.push({width:viewport.width,id:c.id,name:c.name,ok:true});
 }catch(e){checks.push({width:viewport.width,id:c.id,name:c.name,ok:false,error:e.message.slice(0,300)});}}await page.close()}
 await Promise.all([worker(),worker(),worker(),worker()]);
}
await browser.close();const failed=checks.filter(c=>!c.ok);writeFileSync('consolidated-browser-audit.json',JSON.stringify({checks,failed},null,2));console.log('ALL_ASC_CATEGORY_BROWSER_CHECKS',checks.length,'FAILED',failed.length);for(const f of failed)console.log('CATEGORY_FAILED',JSON.stringify(f));assert.equal(failed.length,0);
