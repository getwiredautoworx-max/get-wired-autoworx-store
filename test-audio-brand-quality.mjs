import { chromium } from 'playwright';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
const e=JSON.parse(readFileSync('brand-quality-evidence.json'));const browser=await chromium.launch({headless:true});
try{for(const width of [390,1440]){
 const p=await browser.newPage({viewport:{width,height:900}});
 await p.goto('http://127.0.0.1:8766/preview-audio.html?department=Car%20Audio');
 await p.locator('#brands .brandLogoButton').first().waitFor({timeout:30000});
 assert.equal(await p.locator('#brands .brandLogoButton').count(),12);
 for(const [brand,record] of Object.entries(e.logos)){
  const b=p.locator('#brands .brandLogoButton').filter({has:p.locator('span', {hasText:brand})});
  const btn=p.locator('#brands .brandLogoButton').filter({hasText:brand});
  const a=p.locator('#brands .brandLogoButton[aria-label="'+brand+'"]');
  assert.equal(await a.count(),1,brand);
  if(record.status==='CANDIDATE_LOCALIZED'){const img=a.locator('img');await img.evaluate(i=>i.decode());assert.ok(await img.evaluate(i=>i.naturalWidth>0));}
  else{assert.equal(await a.locator('img').count(),0);assert.ok((await a.innerText()).trim().length);}
  assert.ok(await a.getAttribute('href'));
 }
 await p.close();
 console.log('TARGETED_BRAND_BROWSER_PASS',width);
}}finally{await browser.close()}
