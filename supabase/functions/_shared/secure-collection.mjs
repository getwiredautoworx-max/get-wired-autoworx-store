// Isolated server-side collection gate. Requires trusted payment and identity evidence.
// Persistent transactional integration is mandatory before production use.
const encoder=new TextEncoder();
const fail=(code)=>{throw new Error(code)};
const require=(v,c)=>{if(!v)fail(c)};
const date=(v)=>{const t=Date.parse(v);require(Number.isFinite(t),'INVALID_TIME');return t};
const hex=(bytes)=>Array.from(new Uint8Array(bytes),x=>x.toString(16).padStart(2,'0')).join('');
export function generateCollectionPin(cryptoApi=globalThis.crypto){
  const a=new Uint32Array(1), ceiling=Math.floor(2**32/1000000)*1000000;
  do{cryptoApi.getRandomValues(a)}while(a[0]>=ceiling);
  return String(a[0]%1000000).padStart(6,'0');
}
export async function collectionDigest({secret,orderId,collectorId,appointmentId,issuanceId,pin},cryptoApi=globalThis.crypto){
  require(secret instanceof Uint8Array&&secret.byteLength>=32,'INVALID_SECRET');
  require(typeof pin==='string'&&/^\d{6}$/.test(pin),'INVALID_PIN');
  require([orderId,collectorId,appointmentId,issuanceId].every(x=>typeof x==='string'&&x.length>0),'INVALID_BINDING');
  const key=await cryptoApi.subtle.importKey('raw',secret,{name:'HMAC',hash:'SHA-256'},false,['sign']);
  return hex(await cryptoApi.subtle.sign('HMAC',key,encoder.encode(JSON.stringify(['GW-COLLECTION-V1',orderId,collectorId,appointmentId,issuanceId,pin]))));
}
function equalDigest(a,b){
  if(typeof a!=='string'||typeof b!=='string'||! /^[a-f0-9]{64}$/.test(a)||! /^[a-f0-9]{64}$/.test(b))return false;
  let diff=0;for(let i=0;i<64;i++)diff|=a.charCodeAt(i)^b.charCodeAt(i);return diff===0;
}
export function assertCollectionReady({order,pass,actor,identity,now}){
  require(actor?.authorisedRelease===true&&typeof actor.id==='string'&&actor.id.length>0,'STAFF_NOT_AUTHORISED');
  require(order?.fulfilment==='pickup','NOT_PICKUP');
  require([order.id,order.collectorId,order.appointmentId,order.currentIssuanceId].every(x=>typeof x==='string'&&x.length>0),'INVALID_BINDING');
  require(order.payment?.verified===true&&['BANK_CLEARED','PROVIDER_VERIFIED'].includes(order.payment.source)&&order.payment.status==='PAID','PAYMENT_NOT_VERIFIED');
  require(order.hold===false&&order.fraudReview==='CLEARED','ORDER_ON_HOLD');
  require(order.releaseStatus==='READY'&&order.ownerApproved===true,'NOT_AUTHORISED_FOR_COLLECTION');
  require(pass?.orderId===order.id&&pass.status==='ISSUED'&&!pass.consumedAt,'PASS_NOT_ACTIVE');
  require(pass.collectorId===order.collectorId&&pass.appointmentId===order.appointmentId&&pass.issuanceId===order.currentIssuanceId,'PASS_SUPERSEDED');
  require(identity?.verifiedInPerson===true&&identity.collectorId===order.collectorId&&identity.actorId===actor.id,'COLLECTOR_NOT_VERIFIED');
  require(Number.isInteger(pass.failedAttempts)&&pass.failedAttempts>=0&&pass.failedAttempts<5,'PASS_LOCKED');
  const t=date(now);require(t>=date(order.appointmentStart)&&t<date(order.appointmentEnd)&&t<date(pass.expiresAt),'OUTSIDE_COLLECTION_WINDOW');
  const verifiedAt=date(identity.verifiedAt);require(verifiedAt>=date(order.appointmentStart)&&verifiedAt<=t&&t-verifiedAt<=5*60*1000,'STALE_IDENTITY_VERIFICATION');
  return true;
}
// Caller MUST hold row locks on order and pass; persist returned state and audit in one transaction.
// A failed PIN is a state transition, not a thrown error, so attempt updates can be committed.
export async function evaluateCollection(args,cryptoApi=globalThis.crypto){
  assertCollectionReady(args);
  const {order,pass,actor,pin,secret,now}=args;
  const candidate=typeof pin==='string'&&/^\d{6}$/.test(pin)?await collectionDigest({secret,orderId:order.id,collectorId:pass.collectorId,appointmentId:pass.appointmentId,issuanceId:pass.issuanceId,pin},cryptoApi):null;
  if(!equalDigest(candidate,pass.digest)){
    const failedAttempts=pass.failedAttempts+1;
    return {released:false,passStatus:failedAttempts>=5?'LOCKED':'ISSUED',failedAttempts,event:'COLLECTION_PIN_REJECTED'};
  }
  return {released:true,passStatus:'CONSUMED',orderStatus:'RELEASED',consumedAt:now,actorId:actor.id,collectorId:pass.collectorId,orderId:order.id,event:'COLLECTION_RELEASED'};
}
