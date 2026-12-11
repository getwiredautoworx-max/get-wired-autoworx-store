import {chromium} from 'playwright';import assert from 'node:assert/strict';import {readFileSync,writeFileSync} from 'node:fs';
const base='http://127.0.0.1:8766',report=JSON.parse(readFileSync('category-audit.json')),browser=await chromium.launch({headless:true});
const cats=JSON.parse(readFileSync('audit-site/assets/category-tree.json')).categories,parts=JSON.parse(readFileSync('audit-site/assets/new-parts-review.json')).records;
const checks=[];
for(const viewport of [{width:390,height:844},{width:1440,height:900}]){
 const home=await browser.newPage({viewport});await home.goto(base+'/owner-preview.html');const frame=home.frameLocator('iframe').first();
 await frame.locator('#categoryGrid .rootCategoryLink').first().waitFor({timeout:30000});
 assert.equal(await frame.locator('body').evaluate(()=>window.gwProducts.length),2937);
 for(const root of report.categories.filter(c=>c.total>0&&!cats.find(x=>x.id===c.id).parent_id&&c.nativeBranch)){
  try{await frame.locator('#categoryGrid a[href*="'+root.id+'"]').first().waitFor({timeout:3000});checks.push({width:viewport.width,path:root.path,check:'home',ok:true})}catch(e){checks.push({width:viewport.width,path:root.path,check:'home',ok:false,error:e.message.slice(0,220)})}
 }
 await home.close();
 const targets=report.categories.filter(c=>c.total>0&&(c.nativeBranch||parts.some(p=>p.categoryId===c.id)));
 let i=0;
 async function worker(){const page=await browser.newPage({viewport});while(i<targets.length){const c=targets[i++];try{
  if(c.nativeBranch){await page.goto(base+'/preview-category.html?id='+encodeURIComponent(c.id));await page.locator('#grid a.card').first().waitFor({timeout:15000});const kids=report.categories.filter(x=>x.total>0&&cats.find(z=>z.id===x.id).parent_id===c.id);assert.equal(await page.locator('#grid a.card').count(),kids.length);for(const k of kids)assert.ok(await page.locator('#grid a.card a, #grid a.card').evaluateAll((els,id)=>els.some(e=>decodeURIComponent(e.getAttribute('href')||'').includes(id)),k.id),k.path);}
  else {await page.goto(base+'/index-new.html?ownerPreview=1&category='+encodeURIComponent(c.id)+'#shop');await page.locator('article.product[data-id^="owner-parts-"]').first().waitFor({timeout:15000});assert.equal(await page.locator('#productCount').innerText(),c.direct+' products');await page.locator('article.product img').first().evaluate(img=>img.decode());}
  checks.push({width:viewport.width,path:c.path,check:'category',ok:true});
 }catch(e){checks.push({width:viewport.width,path:c.path,check:'category',ok:false,error:e.message.slice(0,300)});}}await page.close();}
 await Promise.all([worker(),worker(),worker()]);
}
await browser.close();const failed=checks.filter(c=>!c.ok);writeFileSync('category-browser-audit.json',JSON.stringify({checks,failed},null,2));console.log('CATEGORY_BROWSER_AUDIT',checks.length,'checks',failed.length,'failures');for(const f of failed)console.log('CATEGORY_FAILED',JSON.stringify(f));assert.equal(failed.length,0);
