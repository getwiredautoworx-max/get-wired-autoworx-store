// Monetary and quantity validation shared by the existing single-line supplier quote flow.
// Prices are VAT-inclusive; packaging is server-derived, not an editable customer charge.
export const MAX_UNIT_PRICE_CENTS=100000000;
export function requestQuantity(value=1){
 const q=typeof value==='number'?value:typeof value==='string'&&/^[0-9]+$/.test(value)?Number(value):NaN;
 if(!Number.isSafeInteger(q)||q<1||q>99)throw new Error('Quantity must be between 1 and 99.');
 return q;
}
export function moneyCents(value,label,{allowZero=false}={}){
 if(typeof value!=='number'&&typeof value!=='string')throw new Error('Invalid '+label);
 if(typeof value==='string'&&!/^[0-9]+(?:\.[0-9]{1,2})?$/.test(value.trim()))throw new Error('Invalid '+label);
 const n=Number(value),c=Math.round(n*100);
 if(!Number.isFinite(n)||!Number.isSafeInteger(c)||Math.abs(n*100-c)>0.000001||c<(allowZero?0:1)||c>MAX_UNIT_PRICE_CENTS)throw new Error('Invalid '+label);
 return c;
}
export function legacyOfferTotals({requestedQuantity,quantity,unitPrice,stockAvailable,deliveryTotal=0,extraVat=0,supplierValidUntil,expiresAt,now=Date.now()}){
 const requested=requestQuantity(requestedQuantity),q=requestQuantity(quantity??requested);
 if(q!==requested)throw new Error('Legacy offer must match the requested quantity; use revised basket workflow for partial acceptance.');
 if(!Number.isSafeInteger(stockAvailable)||stockAvailable<q)throw new Error('Supplier stock confirmation is required.');
 const valid=Date.parse(supplierValidUntil);
 if(!Number.isFinite(now)||!Number.isFinite(valid)||valid<=now)throw new Error('Current supplier validity is required.');
 const expiry=expiresAt?Date.parse(expiresAt):Math.min(valid,now+86400000);
 if(!Number.isFinite(expiry)||expiry<=now||expiry>valid)throw new Error('Offer expiry must be within supplier confirmation.');
 const unit=moneyCents(unitPrice,'VAT-inclusive selling price'),delivery=moneyCents(deliveryTotal,'delivery fee',{allowZero:true});
 if(moneyCents(extraVat,'additional VAT',{allowZero:true})!==0)throw new Error('Selling price already includes VAT.');
 const merchandise=unit*q,packaging=3500*q,total=merchandise+packaging+delivery;
 return {unit:unit/100,quantity:q,merchandise:merchandise/100,packaging:packaging/100,delivery:delivery/100,total:total/100,expiresAt:new Date(expiry).toISOString()};
}
