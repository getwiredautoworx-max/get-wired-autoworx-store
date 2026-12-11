import assert from 'node:assert/strict';
const url='https://ojytykqpvonxvepprgbh.supabase.co/functions/v1/basket-quote-only',key='sb_publishable_rSKAEYqQheFAljUmro6uGA_MmBm-l3w';
const send=(action,token)=>fetch(url,{method:'POST',headers:{apikey:key,'Content-Type':'application/json',...(token?{Authorization:'Bearer '+token}:{})},body:JSON.stringify({action})});
let r=await send('request');assert.equal(r.status,401);
r=await send('customer_quotes','invalid-fixture-token');assert.equal(r.status,401);
for(const action of ['accept','create_order','payment','release_collection','customer_orders','owner_payment']){r=await send(action,'invalid-fixture-token');assert.equal(r.status,400,action);}
r=await fetch(url,{method:'OPTIONS',headers:{Origin:'https://7d3f43af.get-wired-autoworx-store.pages.dev','Access-Control-Request-Method':'POST','Access-Control-Request-Headers':'authorization,apikey,content-type'}});assert.equal(r.status,204);
console.log('LIVE_QUOTE_ONLY_AUTH_AND_PURCHASE_DENIAL_PASS');
