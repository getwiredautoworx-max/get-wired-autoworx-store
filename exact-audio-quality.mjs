import { chromium } from 'playwright';
import assert from 'node:assert/strict';
import { writeFileSync } from 'node:fs';
const base='https://edf0f30a.get-wired-autoworx-store.pages.dev';
const browser=await chromium.launch({headless:true});
const report={release:'a671892e4ce2fd1d35b270836c3bcc83331eb655',base,productImages:[],logos:[],duplicateImageReferences:[],notes:['Image decode is availability evidence, not exact model or logo identity verification. Existing ASC tests not repeated.']};
try {
 const page=await browser.newPage({viewport:{width:1440,height:900}});
 const marker=await (await page.request.get(base+'/qa-build-result.json')).json();
 assert.equal(marker.commit,report.release);assert.equal(marker.new_parts.total_native_products,3726);
 const catalogue=await (await page.request.get(base+'/assets/audio-catalogue-primary-preview.json')).json();
 const rows=catalogue.records;assert.equal(rows.length,619);
 const key=p=>String(p.publicSku||p.sku||p.id||p.modelNumber||p.title);
 const grouped=new Map();
 for(const p of rows){const ref=String(p.imageUrl||'').trim();if(ref){if(!grouped.has(ref))grouped.set(ref,[]);grouped.get(ref).push(p)}}
 report.duplicateImageReferences=[...grouped.values()].filter(v=>v.length>1).map(v=>v.map(p=>({id:key(p),brand:p.brand,model:p.modelNumber||p.title})));
 report.metadata={records:rows.length,missingTitle:rows.filter(p=>!String(p.title||p.name||'').trim()).map(key),missingDescription:rows.filter(p=>!String(p.description||'').trim()).map(key),missingImageStatus:rows.filter(p=>!p.imageStatus).map(key),imageStatuses:Object.fromEntries([...new Set(rows.map(p=>p.imageStatus||'none'))].map(s=>[s,rows.filter(p=>(p.imageStatus||'none')===s).length])),brands:[...new Set(rows.map(p=>p.brand).filter(Boolean))],nonemptySpecifications:rows.filter(p=>p.specifications&&(typeof p.specifications==='string'?p.specifications.trim():Object.keys(p.specifications).length)).length};
 await page.goto(base+'/preview-audio.html',{waitUntil:'domcontentloaded'});
 const refs=[...grouped.keys()];const results=await page.evaluate(async refs=>{
   const out=new Array(refs.length);let cursor=0;
   const worker=async()=>{while(cursor<refs.length){const i=cursor++,ref=refs[i];let uri;try{uri=new URL(ref,location.href);if(!['https:','data:'].includes(uri.protocol))throw Error('UNSUPPORTED_SCHEME');if(uri.protocol==='https:'&&(uri.username||uri.password||/^(localhost|127\.|10\.|192\.168\.|169\.254\.)/i.test(uri.hostname)))throw Error('UNSAFE_URI');}catch{out[i]={ok:false,reason:'INVALID_REFERENCE'};continue;}
   out[i]=await new Promise(resolve=>{const img=new Image();let done=false;const finish=x=>{if(done)return;done=true;clearTimeout(timer);img.onload=null;img.onerror=null;resolve(x)};const timer=setTimeout(()=>finish({ok:false,reason:'TIMEOUT'}),12000);img.onload=()=>finish({ok:img.naturalWidth>0&&img.naturalHeight>0,width:img.naturalWidth,height:img.naturalHeight});img.onerror=()=>finish({ok:false,reason:'DECODE_OR_NETWORK_FAILURE'});img.src=uri.href;});}};
   await Promise.all(Array.from({length:12},worker));return out;
 },refs);
 const byRef=new Map(refs.map((ref,i)=>[ref,results[i]]));
 report.productImages=rows.map(p=>({id:key(p),brand:p.brand,model:p.modelNumber||p.title,...(byRef.get(String(p.imageUrl||'').trim())||{ok:false,reason:'MISSING_REFERENCE'})}));
 for(const department of ['Car Audio','Home Entertainment','Band & Live Sound','DJ','Studio Equipment','Musical Instruments','Marine Audio','Lifestyle']){
   await page.goto(base+'/preview-audio.html?department='+encodeURIComponent(department),{waitUntil:'domcontentloaded'});
   await page.waitForFunction(()=>document.querySelector('#audioResultCount')?.textContent.includes('combined catalogue records'),{},{timeout:30000});
   const logos=await page.locator('#brands .brandLogoButton').evaluateAll(async buttons=>Promise.all(buttons.map(async b=>{const label=b.getAttribute('aria-label')||b.textContent.trim();const img=b.querySelector('img');if(!img)return {label,ok:false,reason:'TEXT_FALLBACK'};let ok=false;try{await Promise.race([img.decode(),new Promise((_,reject)=>setTimeout(()=>reject(Error('timeout')),12000))]);ok=img.naturalWidth>0&&img.naturalHeight>0}catch{}return {label,ok,reason:ok?'DECODED':'MISSING_OR_UNDECODABLE'};})));
   report.logos.push(...logos.map(x=>({...x,department})));
 }
 report.summary={audioRecords:rows.length,imagesDecoded:report.productImages.filter(x=>x.ok).length,imagesUnverified:report.productImages.filter(x=>!x.ok).length,sharedReferenceGroups:report.duplicateImageReferences.length,logoButtons:report.logos.length,logosDecoded:report.logos.filter(x=>x.ok).length,logosNotDecoded:report.logos.filter(x=>!x.ok).length};
 console.log('EXACT_AUDIO_QA_RESULT',JSON.stringify(report.summary));
}finally{writeFileSync('exact-audio-quality.json',JSON.stringify(report,null,2));await browser.close()}
