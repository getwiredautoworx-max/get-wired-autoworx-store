import {chromium} from 'playwright';import assert from 'node:assert/strict';import {readFileSync} from 'node:fs';
const base=process.env.TEST_BASE||'http://127.0.0.1:8766';const browser=await chromium.launch({headless:true});
async function common(frame,width){await frame.locator('.gwUnifiedHeader').waitFor();await frame.locator('.gwUnifiedFooter').waitFor();const style=await frame.locator('body').evaluate(async b=>{await document.fonts.ready;return {font:getComputedStyle(b).fontFamily,title:getComputedStyle(document.querySelector('main h1,main h2')||b).fontFamily,loaded:document.fonts.check('800 22px "GW Condensed"'),overflow:b.scrollWidth<=b.clientWidth+3,heads:document.querySelectorAll('.gwUnifiedHeader').length}});assert.ok(style.font.includes('GW Text'),JSON.stringify(style));assert.equal(style.loaded,true);assert.equal(style.overflow,true,JSON.stringify(style));assert.equal(style.heads,1);assert.ok(await frame.locator('.gwMasterLogo img').evaluate(async i=>{await i.decode();return i.naturalWidth>0}));}
try{for(const width of [390,1440]){
const p=await browser.newPage({viewport:{width,height:950}});await p.goto(base+'/owner-preview.html',{waitUntil:'domcontentloaded'});let f=p.frameLocator('iframe').first();await common(f,width);await p.waitForFunction(()=>document.querySelector('iframe')?.contentWindow?.gwProducts?.length===3726,{},{timeout:45000});
const tiles=f.locator('#categoryGrid .rootCategoryLink');assert.equal(await tiles.count(),11);assert.equal(await f.locator('#allProductsGrid article').count(),0);assert.equal(await f.locator('#shop').isVisible(),false);assert.equal(await f.locator('#featuredGrid .gwSpecial').count(),4);
for(const tile of await tiles.all()){assert.ok(await tile.isVisible());await tile.locator('img').evaluate(i=>i.decode())}
await p.screenshot({path:'reference-home-'+width+'.png'});await f.locator('#featured').scrollIntoViewIfNeeded();await p.screenshot({path:'reference-specials-'+width+'.png'});
await f.locator('#gwReferenceSearch input').fill('GWRG001');await f.locator('#gwReferenceSearch button').click();await f.locator('#partSearchResults [data-view-part]').first().waitFor({timeout:10000});await f.locator('.partSearchClose').click();
await tiles.filter({hasText:'Auto Electrical Spares'}).locator('a').click();await f.locator('#grid a.card').first().waitFor({timeout:30000});await common(f,width);await p.screenshot({path:'reference-category-'+width+'.png'});
await p.close();
for(const [label,path,selector] of [
 ['audio','preview-audio.html?department=Car%20Audio','#brands button, #components button, .audioProduct'],
 ['brand','preview-audio-brand.html?department=Car%20Audio&brand=Kicker','#content a'],
 ['products','preview-audio-products.html?department=Car%20Audio&brand=Kicker&component=Amplifiers','#content'],
 ['checkout','checkout-v2.html','main'],
 ['policy','terms-and-conditions.html','main'],
 ['quote','quote-review-demo.html','main']]){
const q=await browser.newPage({viewport:{width,height:950}});await q.goto(base+'/'+path,{waitUntil:'domcontentloaded'});await q.locator(selector).first().waitFor({state:'attached',timeout:30000});await common(q,width);if(label==='products'||label==='brand'||label==='checkout')await q.screenshot({path:'reference-'+label+'-'+width+'.png'});await q.close()}
console.log('SHARED_SHELL_BROWSER_PASS',width,11,3726)
}}finally{await browser.close()}
