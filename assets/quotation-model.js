// Shared quote UI domain rules. Preview transport is entirely local; live transport
// only exposes the six deployed quote-only actions. No purchase or payment method.
export const actions=new Set(['request','read','customer_quotes','owner_quotes','owner_detail','owner_issue']);
const SKU=/^GW-[0-9A-F]{8}$/;
const UUID=/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
export const validSku=s=>typeof s==='string'&&SKU.test(s);
export function canonical(product,map){
 const ref=product.nativePart?product.public_sku:product.brand&&product.specifications?.Model?product.brand+':'+product.specifications.Model:product.public_sku;
 const v=Object.hasOwn(map,ref)?map[ref]:Object.values(map).includes(ref)?ref:null;
 return validSku(v)?v:null;
}
export function cleanBasket(items,known){
 if(!Array.isArray(items)||items.length>100)throw Error('Invalid basket.');
 const seen=new Set();return items.map(x=>{
  if(!validSku(x.public_sku)||!known.has(x.public_sku)||seen.has(x.public_sku)||!Number.isInteger(x.quantity)||x.quantity<1||x.quantity>99)throw Error('Invalid basket product or quantity.');
  seen.add(x.public_sku);return {public_sku:x.public_sku,quantity:x.quantity};
 });
}
export function addItem(items,sku,known){
 const next=cleanBasket(items,known);if(!known.has(sku))throw Error('Product not in reviewed catalogue.');
 const old=next.find(x=>x.public_sku===sku);if(old){if(old.quantity>=99)throw Error('Maximum quantity is 99.');old.quantity++}else{if(next.length>=100)throw Error('Maximum 100 different products.');next.push({public_sku:sku,quantity:1})}return next;
}
export function requestBody(key,name,phone,items,known){
 if(!UUID.test(key)||typeof name!=='string'||name.trim().length<2||name.trim().length>150||typeof phone!=='string'||phone.trim().length<5||phone.trim().length>40||!items.length)throw Error('Complete your contact details and basket.');
 return {action:'request',request_key:key,customer_name:name.trim(),customer_phone:phone.trim(),items:cleanBasket(items,known).sort((a,b)=>a.public_sku.localeCompare(b.public_sku))};
}
export function issueBody(detail,inputs,days=7,now=Date.now()){
 if(!UUID.test(detail.request_id)||!Number.isInteger(detail.revision)||!Array.isArray(detail.lines)||detail.lines.length!==inputs.length||!Number.isInteger(days)||days<1||days>7)throw Error('Invalid quotation.');
 const valid_until=new Date(now+days*86400000-60000).toISOString();
 const confirmations=detail.lines.map((l,i)=>{
  const v=inputs[i];if(v.line_id!==l.line_id||!UUID.test(l.line_id)||!Number.isInteger(v.confirmed_quantity)||v.confirmed_quantity<0||v.confirmed_quantity>l.requested_quantity)throw Error('Check confirmed quantities.');
  // Deployed service requires a positive verified price even for an unavailable line.
  // Never manufacture a token price: with no price, the owner cannot issue this revision.
  if(!Number.isSafeInteger(v.unit_price_cents)||v.unit_price_cents<1||v.unit_price_cents>100000000)throw Error('Enter the actual supplier-confirmed selling price for every line. Do not invent an unavailable price.');
  return {line_id:l.line_id,confirmed_quantity:v.confirmed_quantity,unit_price_cents:v.unit_price_cents,valid_until};
 });
 return {action:'owner_issue',request_id:detail.request_id,expected_revision:detail.revision,confirmations,valid_until};
}
export function quoteSelection(lines,selected,now=Date.now()){
 let cents=0;const rows=[];for(const l of lines){
 const n=selected[l.line_id]??0;if(!Number.isInteger(n)||n<0||n>l.confirmed_quantity)throw Error('Invalid selected quantity.');
 if(n===0)continue;const price=Math.round(Number(l.unit_price)*100);
 if(!Number.isSafeInteger(price)||price<=0||!Number.isFinite(Date.parse(l.valid_until))||Date.parse(l.valid_until)<=now)throw Error('A selected line needs a fresh supplier quotation.');
 cents+=n*price;rows.push({line_id:l.line_id,quantity:n});
 }return {items:rows,subtotal_cents:cents};
}
export function liveTransport({base,key,getToken,fetcher=fetch}){
 return async(body)=>{
  if(!actions.has(body?.action))throw Error('Only quotation actions are available.');
  const token=getToken();if(!token)throw Error('Sign in first.');
  const res=await fetcher(base+'/functions/v1/basket-quote-only',{method:'POST',headers:{apikey:key,Authorization:'Bearer '+token,'Content-Type':'application/json'},body:JSON.stringify(body),cache:'no-store'});
  const data=await res.json().catch(()=>null);if(!res.ok){const e=Error(res.status===401?'Sign in again.':res.status===403?'Not authorized.':res.status===409?'Quotation changed or could not be saved. Refresh before trying again.':'Quotation service unavailable.');e.status=res.status;throw e}
  return data;
 };
}
// Explicit simulation only. No network, no personal data and no real order creation.
export function demoTransport(storage,products,uuid=()=>crypto.randomUUID(),now=()=>Date.now()){
 const KEY='gw_quote_demo_records_v1',read=()=>JSON.parse(storage.getItem(KEY)||'[]'),save=a=>storage.setItem(KEY,JSON.stringify(a));
 return async(b)=>{
  if(!actions.has(b?.action))throw Error('Only quotation actions are available.');
  const all=read();
  if(b.action==='request'){
   const prev=all.find(q=>q.key===b.request_key);if(prev){if(JSON.stringify(prev.items)!==JSON.stringify(b.items))throw Error('Request changed.');return {request_id:prev.request_id,status:'REQUESTED',replay:true}}
   const q={request_id:uuid(),key:b.request_key,items:b.items,customer_name:'Preview customer',customer_email:'preview@example.invalid',customer_phone:'Demo only',created_at:new Date(now()).toISOString(),revision:0,status:'REQUESTED',lines:b.items.map(x=>({line_id:uuid(),sku:x.public_sku,product_name:products.get(x.public_sku).name,requested_quantity:x.quantity,confirmed_quantity:null,unit_price:null}))};all.unshift(q);save(all);return {request_id:q.request_id,status:q.status};
  }
  if(b.action==='customer_quotes'||b.action==='owner_quotes')return {items:all.slice(b.offset||0,(b.offset||0)+50).map(q=>({request_id:q.request_id,customer_name:q.customer_name,revision:q.revision,status:q.status,created_at:q.created_at,expires_at:q.expires_at,line_count:q.lines.length}))};
  const q=all.find(x=>x.request_id===b.request_id);if(!q)throw Error('Quotation not found.');
  if(b.action==='owner_detail')return q;
  if(b.action==='read')return {request_id:q.request_id,quote_id:q.request_id,status:q.status==='SENT'&&Date.parse(q.expires_at)<=now()?'EXPIRED':q.status,revision:q.revision,expires_at:q.expires_at,lines:q.revision?q.lines.map(l=>({...l,unit_price:l.confirmed_quantity>0?l.unit_price:null})):[]};
  if(b.action==='owner_issue'){
   if(q.revision!==b.expected_revision)throw Error('Quotation changed. Refresh.');
   if(b.confirmations.length!==q.lines.length)throw Error('All lines require confirmation.');
   q.lines=q.lines.map(l=>{const c=b.confirmations.find(x=>x.line_id===l.line_id);if(!c)throw Error('Missing line.');return {...l,confirmed_quantity:c.confirmed_quantity,unit_price:c.unit_price_cents/100,valid_until:c.valid_until}});
   q.revision++;q.status='SENT';q.expires_at=b.valid_until;save(all);return {quote_id:q.request_id,revision:q.revision,expires_at:q.expires_at};
  }
 };
}
