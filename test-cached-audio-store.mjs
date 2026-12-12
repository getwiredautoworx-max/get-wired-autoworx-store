import {chromium} from 'playwright';import assert from 'node:assert/strict';import {createHash} from 'node:crypto';import {readFile} from 'node:fs/promises';
const base=process.env.TEST_BASE;const manifest=JSON.parse(await readFile('image-reference-reconciliation.json','utf8'));assert.equal(manifest.cached+manifest.held,617);
const b=await chromium.launch({headless:true});try{
 for(const width of [390,1440]){
 const page=await b.newPage({viewport:{width,height:900}});const requests=[];page.on('request',r=>{if(/supabase\.co/.test(r.url())&&!['GET','HEAD','OPTIONS'].includes(r.method()))requests.push(r.url())});
 await page.route('https://ojytykqpvonxvepprgbh.supabase.co/**',r=>r.fulfill({status:200,contentType:'application/json',body:'[]'}));
 await page.goto(base+'/owner-preview.html');const f=page.frameLocator('iframe').first();await f.locator('#categoryGrid .rootCategoryLink').first().waitFor();assert.equal(await f.locator('#categoryGrid .rootCategoryLink').count(),11);
 const sample=manifest.records.filter(r=>r.status==='CACHED');for(const x of [sample[0],sample[Math.floor(sample.length/2)],sample.at(-1)]){
 const res=await page.request.get(base+x.image_path);assert.equal(res.status(),200);assert.equal(createHash('sha256').update(await res.body()).digest('hex'),x.sha256);
 }
 await f.locator('.gwQuoteLink').click();await f.locator('#gwQuoteSearch').waitFor();await f.locator('#gwQuoteSearch').fill('43C104');await f.getByRole('button',{name:'ADD TO BASKET',exact:true}).first().click();assert.equal(await f.locator('#gwBasketCount').innerText(),'1');assert.deepEqual(requests,[]);console.log('AUDIO_CACHE_SHELL_AND_QUOTE_SMOKE_PASS',width);await page.close()
 }
 // Verify every hosted cache path, comparing exact SHA256 bytes in bounded batches.
 const context=await b.newContext();const list=manifest.records.filter(r=>r.status==='CACHED');for(let i=0;i<list.length;i+=12){await Promise.all(list.slice(i,i+12).map(async x=>{const res=await context.request.get(base+x.image_path,{timeout:30000});assert.equal(res.status(),200,x.public_sku);assert.equal(createHash('sha256').update(await res.body()).digest('hex'),x.sha256,x.public_sku)}))}await context.close();console.log('ALL_CACHED_AUDIO_ASSET_HOSTED_HASHES_PASS',list.length);
}finally{await b.close()}
