import assert from 'node:assert/strict';
import test from 'node:test';
import {classifyBasket,quoteTotals,assertAcceptedTotal} from '../supabase/functions/_shared/hybrid-quote.mjs';
const now='2026-12-04T10:00:00Z',until='2026-12-04T11:00:00Z';
const line={id:'a',sku:'GW-12345678',status:'CONFIRMED',unitCents:99900,confirmedQuantity:3,requestedQuantity:3,validUntil:until};
const q={id:'q1',customerId:'c1',revision:2,status:'SENT',expiresAt:until,lines:[line,{...line,id:'b',sku:'GW-87654321',status:'UNAVAILABLE'}]};
const base={quote:q,latestRevision:2,customerId:'c1',selection:[{lineId:'a',quantity:2}],fulfilment:'pickup',now};
test('mixed cart requires both current price and stock confirmation; aggregates duplicates',()=>{const c={priceConfirmed:true,stockConfirmed:true,availableQuantity:2,unitCents:99900,validUntil:until};const map=new Map([[line.sku,c],['GW-87654321',{...c,stockConfirmed:false}]]);assert.deepEqual(classifyBasket([{sku:line.sku,quantity:1},{sku:line.sku,quantity:1},{sku:'GW-87654321',quantity:1}],map,now),{confirmed:[{sku:line.sku,quantity:2,unitCents:99900}],pending:[{sku:'GW-87654321',quantity:1}]});assert.equal(classifyBasket([{sku:line.sku,quantity:3}],map,now).pending.length,1)});
test('partial acceptance, packaging per unit and free pickup; ignores client price',()=>{const x=quoteTotals({...base,selection:[{lineId:'a',quantity:2,unitCents:1}]});assert.equal(x.subtotalCents,199800);assert.equal(x.packagingCents,7000);assert.equal(x.totalCents,206800);assert.equal(x.deliveryCents,0);assert.throws(()=>assertAcceptedTotal(x,1),/TOTAL_CHANGED/)});
test('expired, superseded and foreign quotations rejected',()=>{assert.throws(()=>quoteTotals({...base,now:until}),/QUOTE_EXPIRED/);assert.throws(()=>quoteTotals({...base,latestRevision:3}),/SUPERSEDED/);assert.throws(()=>quoteTotals({...base,customerId:'other'}),/FORBIDDEN/)});
test('unavailable, duplicate, fractional and excessive quantities rejected',()=>{for(const [selection,err] of [[[{lineId:'b',quantity:1}],/UNAVAILABLE/],[[{lineId:'a',quantity:1},{lineId:'a',quantity:1}],/DUPLICATE/],[[{lineId:'a',quantity:1.2}],/INVALID_QUANTITY/],[[{lineId:'a',quantity:4}],/RECONFIRMATION/]])assert.throws(()=>quoteTotals({...base,selection}),err)});
test('delivery requires a valid rate bound to exact revision, destination and selected quantities',()=>{const x=quoteTotals(base);const destinationHash='a'.repeat(64);const rate={binding:x.binding,validUntil:until,amountCents:8500,destinationHash};const delivery={...base,fulfilment:'delivery',verifiedDelivery:rate,destinationHash};assert.equal(quoteTotals(delivery).totalCents,215300);assert.throws(()=>quoteTotals({...delivery,selection:[{lineId:'a',quantity:1}]}),/DELIVERY_REQUOTE/);assert.throws(()=>quoteTotals({...delivery,destinationHash:'b'.repeat(64)}),/DELIVERY_REQUOTE/);assert.throws(()=>quoteTotals({...delivery,destinationHash:undefined}),/DELIVERY_REQUOTE/);assert.throws(()=>quoteTotals({...delivery,verifiedDelivery:undefined}),/DELIVERY_REQUOTE/);assert.throws(()=>quoteTotals({...base,verifiedDelivery:rate}),/UNEXPECTED_DELIVERY_QUOTE/)});
test('expired supplier confirmation rejected independently of quote expiry',()=>assert.throws(()=>quoteTotals({...base,quote:{...q,lines:[{...line,validUntil:now}]}}),/CONFIRMATION_EXPIRED/));
test('invalid persisted quote and product identities fail closed',()=>{assert.throws(()=>quoteTotals({...base,quote:{...q,id:''}}),/INVALID_QUOTE_ID/);assert.throws(()=>quoteTotals({...base,quote:{...q,lines:[{...line,sku:'INVALID'}]}}),/INVALID_SKU/)});

test('quote and direct-cart quantity limits match existing order RPC; duplicate quote SKUs rejected',()=>{assert.throws(()=>classifyBasket([{sku:line.sku,quantity:60},{sku:line.sku,quantity:40}],new Map(),now),/INVALID_QUANTITY/);assert.throws(()=>quoteTotals({...base,quote:{...q,lines:[line,{...line,id:'different'}]}}),/DUPLICATE_QUOTE_SKU/);assert.throws(()=>quoteTotals({...base,selection:[{lineId:'a',quantity:100}]}),/INVALID_QUANTITY/)});


test('high-value items are accepted consistently with the legacy quotation price ceiling',()=>{
 const high=1250000; const offer={...line,unitCents:high};
 const c={priceConfirmed:true,stockConfirmed:true,unitCents:high,availableQuantity:3,validUntil:until};
 assert.equal(classifyBasket([{sku:line.sku,quantity:2}],new Map([[line.sku,c]]),now).confirmed[0].unitCents,high);
 const totals=quoteTotals({...base,quote:{...q,lines:[offer]}});
 assert.equal(totals.totalCents,2507000);
 const max=100000000;
 assert.equal(quoteTotals({...base,quote:{...q,lines:[{...offer,unitCents:max}]}}).totalCents,200007000);
 assert.equal(classifyBasket([{sku:line.sku,quantity:2}],new Map([[line.sku,{...c,unitCents:max+1}]]),now).pending.length,1);
 assert.throws(()=>quoteTotals({...base,quote:{...q,lines:[{...offer,unitCents:max+1}]}}),/INVALID_PRICE/);
});
