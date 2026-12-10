import {chromium} from 'playwright';
import fs from 'node:fs';
import assert from 'node:assert/strict';
const data=JSON.parse(fs.readFileSync('releases/asc-revision2/public-manifest.json','utf8'));
const cats=JSON.parse(fs.readFileSync('assets/category-tree.json','utf8')).categories.map(c=>({...c,active:true}));
const rows=data.records.map((p,i)=>({...p,id:'00000000-0000-4000-8000-'+String(i+1).padStart(12,'0'),slug:p.public_sku.toLowerCase(),price:0,stock_quantity:null,active:true,featured:false,image_url:p.image_path,gallery_urls:[]}));
const base='http://127.0.0.1:8765', label='Price On Request due to Limited Stock and Availability';
const browser=await chromium.launch({headless:true});
try{
 for(const width of [1440,390]){
  const page=await browser.newPage({viewport:{width,height:900}});
  page.on('pageerror',e=>console.log('ASC_PRODUCTION_PAGE_ERROR',page.url(),e.message));
  page.on('console',m=>{if(m.type()==='error'&&/Category products load failed|Category navigation load failed/.test(m.text()))console.log('ASC_PRODUCTION_CONSOLE',m.text())});
  await page.route('**/rest/v1/**',async route=>{
   const req=route.request();if(req.method()!=='GET'&&req.method()!=='OPTIONS')throw Error('Unexpected write');
   const url=new URL(req.url()),table=url.pathname.split('/').pop();let payload=table==='categories'?cats:table==='products'?rows:[];
   for(const field of ['id','category_id']){const val=url.searchParams.get(field);if(val?.startsWith('eq.'))payload=payload.filter(p=>p[field]===val.slice(3))}
   await route.fulfill({status:req.method()==='OPTIONS'?204:200,headers:{'access-control-allow-origin':'*','access-control-allow-methods':'GET, OPTIONS','access-control-allow-headers':'apikey,authorization,range,range-unit,content-type', 'content-type':'application/json'},body:req.method()==='OPTIONS'?'':JSON.stringify(payload)});
  });
  await page.route('**/functions/v1/**',route=>route.abort());
  await page.goto(base+'/index-new.html');
  await page.waitForFunction(()=>window.gwProducts?.length===354);
  const root=page.locator('#categoryGrid a[href*="ba263c9f-d038-48bd-bca0-944f3ebdc5e9"]');
  await root.waitFor({timeout:20000});
  assert.match(await root.innerText(),/277 products/);
  const audio=page.locator('#categoryGrid a[href*="1a13bc42-4f54-44f6-9658-36d141b77f4b"]');
  assert.match(await audio.innerText(),/77 products/);
  assert.equal(await page.locator('#categoryGrid a[href*="preview-category"]').count(),0);
  await page.evaluate(()=>window.openPartSearch('GWFP-001'));
  await page.locator('[data-view-part]').first().waitFor();
  await page.locator('[data-view-part]').first().click();
  await page.locator('#productModal.open').waitFor();
  assert.match(await page.locator('#detailContent').innerText(),new RegExp(label));
  await page.goto(base+'/category.html?id=ba263c9f-d038-48bd-bca0-944f3ebdc5e9');
  await page.locator('#grid a.card').first().waitFor();
  assert.equal(await page.locator('#grid a.card').count(),2);
  for(const [name,n,id] of [['Globes & Vehicle Lighting',155,'89595653-97d4-4b18-ba69-117547d32ed0'],['Fuel Pumps',122,'aa530930-84c5-5a84-b1bb-1e2896d67f3b']]){
   await page.goto(base+'/category.html?id=ba263c9f-d038-48bd-bca0-944f3ebdc5e9');
   const tile=page.locator('#grid a.card').filter({hasText:name});await tile.waitFor();assert.match(await tile.innerText(),new RegExp(n+' products'));
   await tile.click();await page.waitForURL('**/products.html?category='+id);
   const cards=page.locator('article.card');await cards.first().waitFor();
   assert.equal(await cards.count(),n);
   assert.ok((await cards.locator('[data-product-price]').allTextContents()).every(x=>x===label));
   const desc=cards.first().locator('.productDescription');assert.equal(await desc.evaluate(el=>getComputedStyle(el).color),'rgb(23, 43, 62)');
   await cards.first().locator('img').evaluate(img=>img.decode());
   await cards.first().locator('a').click();await page.locator('#root .price').waitFor();assert.equal(await page.locator('#root .price').innerText(),label);
  }
  await page.goto(base+'/category.html?id=1a13bc42-4f54-44f6-9658-36d141b77f4b');
  await page.locator('#grid a.card').filter({hasText:'Car Audio'}).click();
  await page.locator('#grid a.card').filter({hasText:'Accessories'}).click();
  await page.locator('#grid a.card').filter({hasText:'Aerials'}).click();
  await page.waitForURL('**/products.html?category=b0b4c7d1-2f68-4c8a-9e51-6d2a3f7b8c90');
  await page.locator('article.card').first().waitFor();assert.equal(await page.locator('article.card').count(),77);
  console.log('ASC_PRODUCTION_NATIVE_BROWSER_PASS',width,354);
  await page.close();
 }
}finally{await browser.close()}
