import {chromium} from 'playwright';import assert from 'node:assert/strict';
const base=process.env.TEST_BASE||'http://127.0.0.1:8766';const supa='https://ojytykqpvonxvepprgbh.supabase.co';const key='sb_publishable_rSKAEYqQheFAljUmro6uGA_MmBm-l3w';
const headers={apikey:key,'Content-Type':'application/json'};
const endpoint=supa+'/functions/v1/customer-account';
const send=(body,auth)=>fetch(endpoint,{method:'POST',headers:{...headers,...(auth?{Authorization:'Bearer '+auth}:{})},body:JSON.stringify(body)});
let response=await send({action:'customer_orders'});assert.equal(response.status,401,'live missing token not blocked');
response=await send({action:'customer_orders'},'invalid-fixture-token');assert.equal(response.status,401,'live invalid token not blocked');
response=await send({action:'owner_issue'},'invalid-fixture-token');assert.equal(response.status,400,'write action not blocked');
console.log('LIVE_READ_ONLY_ACCOUNT_ENDPOINT_DENIAL_PASS');
const browser=await chromium.launch({headless:true});const orderId='00000000-0000-4000-8000-000000000013';const authToken='fixture-account-token';
try{for(const width of [390,1440]){
const page=await browser.newPage({viewport:{width,height:900}});let historyCalls=0,logoutCalls=0;const requests=[];
await page.route(supa+'/**',async route=>{
const req=route.request(),url=req.url(),method=req.method();
const cors={'Access-Control-Allow-Origin':'*','Access-Control-Allow-Headers':'authorization, x-client-info, apikey, content-type','Access-Control-Allow-Methods':'GET,POST,OPTIONS','Content-Type':'application/json'};
const done=(body,status=200)=>route.fulfill({status,headers:cors,body:JSON.stringify(body)});
if(method==='OPTIONS')return route.fulfill({status:204,headers:cors,body:''});
if(url.includes('/auth/v1/token?')){requests.push('login');const body=req.postDataJSON();assert.equal(body.email,'fixture@example.invalid');return done({access_token:authToken})}
if(url.endsWith('/auth/v1/user')){assert.equal(req.headers().authorization,'Bearer '+authToken);return done({id:'fixture',email:'fixture@example.invalid',email_confirmed_at:'2026-12-10T00:00:00Z'})}
if(url.endsWith('/auth/v1/signup')){requests.push('signup');return done({user:{id:'fixture'}})}
if(url.endsWith('/auth/v1/logout')){logoutCalls++;return done({})}
if(url===endpoint){assert.equal(req.headers().authorization,'Bearer '+authToken);const b=req.postDataJSON();assert.ok(!('customer_id'in b));if(b.action==='customer_orders'){historyCalls++;return done({items:[{order_id:orderId,order_number:321,total:200,order_status:'pending',payment_status:'pending'}]})}
if(b.action==='order_detail'){assert.equal(b.order_id,orderId);return done({order_id:orderId,order_number:321,total:200,subtotal:200,packaging_fee:0,delivery_fee:0,payment_status:'pending',order_status:'pending',items:[{sku:'GW-12345678',product_name:'Fixture part',quantity:2,line_total:200}]})}}
return route.abort();
});
await page.goto(base+'/owner-preview.html',{waitUntil:'domcontentloaded'});const frame=page.frameLocator('iframe').first();const link=frame.locator('.gwAccountLink');await link.waitFor();assert.equal(await frame.locator('#categoryGrid .rootCategoryLink').count(),11);await link.click();
await frame.locator('#gwAccountLogin').waitFor();assert.equal(await frame.locator('#gwAccountPrivate').isVisible(),false);
const denied=await frame.locator('body').evaluate(async()=>{try{await fetch('https://ojytykqpvonxvepprgbh.supabase.co/functions/v1/store-checkout',{method:'POST',body:'{}'});return false}catch(e){return String(e).includes('disabled')}});assert.equal(denied,true,'trading guard must remain active');
const moreDenied=await frame.locator('body').evaluate(async()=>{const root='https://ojytykqpvonxvepprgbh.supabase.co';for(const [url,body] of [[root+'/functions/v1/customer-account',{action:'owner_issue'}],[root+'/functions/v1/supplier-quote',{action:'create_request'}],[root+'/rest/v1/orders',{}]]){try{await fetch(url,{method:'POST',body:JSON.stringify(body)});return false}catch(e){if(!String(e).includes('disabled'))return false}}return true});assert.equal(moreDenied,true,'account page must reject all other writes');
assert.ok(await frame.locator('body').evaluate(b=>b.scrollWidth<=b.clientWidth+3));
await frame.locator('#gwAccountEmail').fill('fixture@example.invalid');await frame.locator('#gwAccountPassword').fill('fixture-only-password');await frame.locator('#gwAccountSignup').click();await frame.getByText('Check your email to confirm your account, then sign in.').waitFor({timeout:10000}).catch(async e=>{console.log('ACCOUNT_SIGNUP_STATUS',await frame.locator('#gwAccountStatus').innerText());throw e});assert.equal(await frame.locator('#gwAccountPrivate').isVisible(),false);
await frame.locator('#gwAccountPassword').fill('fixture-only-password');await frame.locator('#gwAccountForm button[type=submit]').click();await frame.getByText('Order #321',{exact:true}).waitFor();
await frame.getByRole('button',{name:'VIEW ORDER'}).click();await frame.getByText('Fixture part',{exact:true}).waitFor();assert.ok((await frame.locator('#gwAccountReceipt').innerText()).includes('200'));
await frame.locator('#gwAccountRefresh').click();await frame.getByText('Order history updated.').waitFor();assert.ok(historyCalls>=2);
await frame.locator('#gwAccountLogout').click();await frame.locator('#gwAccountLogin').waitFor();assert.equal(await frame.locator('#gwAccountPrivate').isVisible(),false);assert.equal(await frame.locator('#gwAccountReceipt').innerText(),'');assert.equal(await frame.locator('body').evaluate(()=>sessionStorage.getItem('gw_customer_access_token')),null);await page.waitForTimeout(300);assert.equal(logoutCalls,1);
assert.deepEqual(requests,['signup','login']);console.log('CUSTOMER_ACCOUNT_BROWSER_PASS',width);await page.close()
}}finally{await browser.close()}
