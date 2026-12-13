import {chromium} from 'playwright';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
const base=(process.env.TEST_BASE||'http://127.0.0.1:8766').replace(/\/$/,'');
const r=JSON.parse(readFileSync('dec12-build-review.json','utf8'));
const browser=await chromium.launch({headless:true});
try{
 const ctx=await browser.newContext();
 const json=async p=>{const x=await ctx.request.get(base+'/'+p);assert.equal(x.status(),200,p);return x.json()};
 const mark=await json('qa-build-result.json');assert.equal(mark.dec12_expansion.total,5128);assert.equal(mark.dec12_expansion.added,1402);assert.equal(mark.dec12_expansion.held,9);
 const parts=(await json('assets/new-parts-review.json')).records;const audio=(await json('assets/audio-catalogue-primary-preview.json')).records;const basket=await json('assets/gw-quotation-catalogue.json');
 assert.equal(parts.length,4509);assert.equal(audio.length,619);assert.equal(basket.length,5128);
 assert.equal(new Set(basket.map(x=>x.public_sku)).size,5128);assert.equal(new Set(parts.map(x=>x.publicSku)).size,4509);
 assert.equal(parts.filter(x=>x.promotion==='Festive Opening Deals').length,249);
 const byRef=new Map(parts.map(x=>[x.publicSku,x]));const bySku=new Map(basket.map(x=>[x.public_sku,x]));
 for(const x of r.records){const p=byRef.get(x.reference);assert.equal(p.categoryId,x.category_id);assert.equal(p.imageUrl,x.image);assert.equal(bySku.get(x.canonical_sku).display_price,x.display_price)}
 for(const x of r.held)assert.ok(!byRef.has(x));
 for(let i=0;i<r.records.length;i+=16){await Promise.all(r.records.slice(i,i+16).map(async x=>{const y=await ctx.request.get(base+'/'+x.image,{timeout:45000});assert.equal(y.status(),200,x.reference);assert.equal(createHash('sha256').update(await y.body()).digest('hex'),x.image_sha256,x.reference)}));}
 await ctx.close();
 for(const width of [390,1440]){
  const p=await browser.newPage({viewport:{width,height:900}});const writes=[];const errors=[];p.on('pageerror',e=>{errors.push(String(e));console.log('PAGE_ERROR',String(e))});
  p.on('request',q=>{if(/supabase\.co/.test(q.url())&&!['GET','HEAD','OPTIONS'].includes(q.method()))writes.push(q.url())});
  await p.route('https://ojytykqpvonxvepprgbh.supabase.co/**',q=>q.fulfill({status:200,contentType:'application/json',body:'[]'}));
  await p.goto(base+'/owner-preview.html',{waitUntil:'domcontentloaded'});
  const f=p.frameLocator('iframe').first();await f.locator('#categoryGrid .rootCategoryLink').first().waitFor({timeout:60000});
  assert.equal(await f.locator('#categoryGrid .rootCategoryLink').count(),13);
  await f.locator('body').evaluate(()=>new Promise((resolve,reject)=>{const end=Date.now()+60000;const tick=()=>{if(window.gwProducts?.length===5128)return resolve();if(Date.now()>end)return reject(Error('incomplete catalogue'));setTimeout(tick,200)};tick()}));
  for(const [name,id] of Object.entries(r.root_ids)){
   await p.goto(base+'/preview-category.html?id='+encodeURIComponent(id),{waitUntil:'domcontentloaded'});
   await p.locator('#grid a.card').first().waitFor({timeout:30000});assert.ok((await p.locator('#heading').innerText()).toLowerCase().includes(name.toLowerCase()));
  }
  const sample=r.records.find(x=>x.main==='Marine');assert.ok(sample);
  await p.goto(base+'/index-new.html?ownerPreview=1&category='+encodeURIComponent(sample.category_id)+'#shop',{waitUntil:'domcontentloaded'});
  await p.waitForFunction(()=>window.gwProducts?.length===5128,{},{timeout:60000});
  const model=await p.evaluate(ref=>window.gwProducts.find(x=>x.public_sku===ref),sample.reference);assert.equal(model.category_id,sample.category_id);assert.equal(model.price,null);
  await p.locator('article.product[data-id^="owner-parts-"]').first().waitFor({timeout:30000});
  const card=p.locator('article.product[data-id^="owner-parts-"]').first();
  const desc=card.locator('.productDescription,[data-product-description]').first();
  await desc.waitFor({timeout:10000});
  const stats=await desc.evaluate(el=>{
    const s=getComputedStyle(el), card=el.closest('article'), frame=card.querySelector('.prodImg'), img=frame.querySelector('img');
    const a=frame.getBoundingClientRect(), b=img.getBoundingClientRect();
    return {ink:s.color,opacity:s.opacity,size:parseFloat(s.fontSize),paper:getComputedStyle(card).backgroundColor,
      fit:getComputedStyle(img).objectFit,inside:b.width>0&&b.height>0&&b.left>=a.left-1&&b.right<=a.right+1&&b.top>=a.top-1&&b.bottom<=a.bottom+1};
  });
  console.log('CARD_CHECK',width,stats);
  assert.equal(stats.ink,'rgb(27, 52, 74)');assert.equal(stats.paper,'rgb(255, 255, 255)');
  assert.equal(stats.opacity,'1');assert.ok(stats.size>=14);assert.equal(stats.fit,'contain');assert.ok(stats.inside);
  await p.locator('.gwUnifiedSearch:visible').first().click();
  await p.locator('#partSearchQuery').fill(sample.reference.replaceAll('-',''));
  await p.locator('#partSearchResults [data-view-part]').first().click();
  await p.locator('#productModal.open').waitFor({timeout:30000});assert.ok((await p.locator('#detailContent').innerText()).includes(sample.reference));
  await p.goto(base+'/quotation-basket.html?add='+encodeURIComponent(sample.canonical_sku));
  await p.locator('#gwBasketRows .gwQuoteRow').first().waitFor({timeout:30000});
  assert.equal(await p.locator('#gwBasketCount').innerText(),'1');assert.ok((await p.locator('#gwBasketRows').innerText()).includes(sample.canonical_sku));assert.deepEqual(writes,[]);assert.deepEqual(errors,[]);
  console.log('DEC12_BROWSER_PASS',width,sample.reference);await p.close();
 }
 console.log('DEC12_ALL_IMAGES_AND_BROWSER_PASS',r.count,r.total);
}finally{await browser.close()}
