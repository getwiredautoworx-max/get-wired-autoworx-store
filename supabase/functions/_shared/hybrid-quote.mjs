// Pure quotation domain rules. Server must supply authenticated identity, latest persisted revision,
// confirmed supplier availability and a server-verified delivery rate; never use client prices.
import {MAX_UNIT_PRICE_CENTS} from './legacy-quote-policy.mjs';
const integer=(n,label,min=0,max=Number.MAX_SAFE_INTEGER)=>{if(!Number.isSafeInteger(n)||n<min||n>max)throw new Error(label);return n};
const need=(v,msg)=>{if(!v)throw new Error(msg)};
const timestamp=(s)=>{const t=Date.parse(s);need(Number.isFinite(t),'INVALID_TIMESTAMP');return t};
const skuValid=s=>typeof s==='string'&&/^GW-[A-Z0-9]{8}$/.test(s);
export function classifyBasket(items,confirmations,now){
  need(Array.isArray(items)&&items.length>0&&items.length<=100,'INVALID_CART');
  need(confirmations instanceof Map,'INVALID_CONFIRMATIONS');
  const grouped=new Map();
  for(const i of items){need(skuValid(i.sku),'INVALID_SKU');const q=integer(i.quantity,'INVALID_QUANTITY',1,99);grouped.set(i.sku,integer((grouped.get(i.sku)||0)+q,'INVALID_QUANTITY',1,99))}
  const at=timestamp(now),confirmed=[],pending=[];
  for(const [sku,quantity] of grouped){const c=confirmations.get(sku);const ready=c?.priceConfirmed===true&&c?.stockConfirmed===true&&Number.isSafeInteger(c.unitCents)&&c.unitCents>0&&c.unitCents<=MAX_UNIT_PRICE_CENTS&&Number.isSafeInteger(c.availableQuantity)&&c.availableQuantity>=quantity&&Number.isFinite(Date.parse(c.validUntil))&&Date.parse(c.validUntil)>at;(ready?confirmed:pending).push({sku,quantity,...(ready?{unitCents:c.unitCents}:{})})}
  return {confirmed,pending};
}
export function quoteTotals({quote,latestRevision,customerId,selection,fulfilment,verifiedDelivery,destinationHash,now}){
  need(quote&&typeof customerId==='string'&&customerId&&quote.customerId===customerId,'FORBIDDEN');
  need(typeof quote.id==='string'&&quote.id.length>0,'INVALID_QUOTE_ID');
  integer(quote.revision,'INVALID_REVISION',1);need(quote.revision===latestRevision,'SUPERSEDED_QUOTE');
  need(quote.status==='SENT','QUOTE_NOT_ACCEPTABLE');
  const at=timestamp(now);need(timestamp(quote.expiresAt)>at,'QUOTE_EXPIRED');
  need(Array.isArray(quote.lines)&&quote.lines.length>0&&quote.lines.length<=100,'INVALID_QUOTE_LINES');
  const lines=new Map(),quotedSkus=new Set();for(const line of quote.lines){need(typeof line.id==='string'&&line.id&&!lines.has(line.id),'DUPLICATE_QUOTE_LINE');need(skuValid(line.sku),'INVALID_SKU');need(!quotedSkus.has(line.sku),'DUPLICATE_QUOTE_SKU');quotedSkus.add(line.sku);lines.set(line.id,line)}
  need(Array.isArray(selection)&&selection.length>0&&selection.length<=lines.size,'EMPTY_OR_INVALID_SELECTION');
  const seen=new Set(),accepted=[];let subtotal=0,units=0;
  for(const item of selection){
    need(!seen.has(item.lineId),'DUPLICATE_SELECTION');seen.add(item.lineId);
    const l=lines.get(item.lineId);need(l&&l.status==='CONFIRMED','LINE_UNAVAILABLE');
    need(timestamp(l.validUntil)>at,'CONFIRMATION_EXPIRED');
    need(skuValid(l.sku),'INVALID_SKU');
    const quantity=integer(item.quantity,'INVALID_QUANTITY',1,99);
    need(quantity<=integer(l.confirmedQuantity,'INVALID_CONFIRMED_QUANTITY',1,99),'QUANTITY_RECONFIRMATION_REQUIRED');
    need(quantity<=integer(l.requestedQuantity,'INVALID_REQUESTED_QUANTITY',1,99),'QUANTITY_RECONFIRMATION_REQUIRED');
    const unitCents=integer(l.unitCents,'INVALID_PRICE',1,MAX_UNIT_PRICE_CENTS);
    subtotal=integer(subtotal+unitCents*quantity,'TOTAL_OVERFLOW');units=integer(units+quantity,'QUANTITY_OVERFLOW');
    accepted.push({lineId:l.id,sku:l.sku,quantity,unitCents});
  }
  accepted.sort((a,b)=>a.lineId<b.lineId?-1:a.lineId>b.lineId?1:0);
  const binding=JSON.stringify([quote.id,quote.revision,accepted.map(l=>[l.lineId,l.quantity])]);
  const packaging=integer(fulfilment==='pickup'?0:units*3500,'TOTAL_OVERFLOW');
  let delivery=0;
  if(fulfilment==='delivery'){
    // Both hashes must come from trusted server-side canonical destination verification.
    need(typeof destinationHash==='string'&&/^[a-f0-9]{64}$/.test(destinationHash)&&verifiedDelivery?.destinationHash===destinationHash,'DELIVERY_REQUOTE_REQUIRED');
    need(verifiedDelivery?.binding===binding&&timestamp(verifiedDelivery.validUntil)>at,'DELIVERY_REQUOTE_REQUIRED');
    delivery=integer(verifiedDelivery.amountCents,'INVALID_DELIVERY',0,100000000);
  }else {
    need(fulfilment==='pickup','INVALID_FULFILMENT');
    need(verifiedDelivery==null&&destinationHash==null,'UNEXPECTED_DELIVERY_QUOTE');
  }
  return {quoteId:quote.id,revision:quote.revision,accepted,subtotalCents:subtotal,packagingCents:packaging,deliveryCents:delivery,totalCents:integer(subtotal+packaging+delivery,'TOTAL_OVERFLOW'),binding};
}
export function assertAcceptedTotal(snapshot,expectedCents){need(integer(expectedCents,'INVALID_ACCEPTED_TOTAL')===snapshot.totalCents,'TOTAL_CHANGED');return snapshot}
