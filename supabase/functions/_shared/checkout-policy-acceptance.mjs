// Isolated candidate: not wired into checkout or deployed.
// All context fields MUST come from an authenticated server-side checkout snapshot.
// checkoutHash must bind canonical items, quantities, prices, fees, delivery/collection, destination and quote revision.
// Hashes must identify immutable full policy/notice snapshots retained privately.
// Persist the record atomically with the accepted quote/order; never accept a record supplied by the browser.
// Integration must enforce current quote status, latest revision, auth, payment idempotency and transaction locking.
function checkoutPolicyAcceptance(){
 const fail=(code)=>{throw new Error(code)};
 const need=(value,code)=>{if(!value)fail(code)};
 const id=(v)=>typeof v==="string"&&v.length>0&&v.length<=200&&v.trim()===v;
 const hash=(v)=>typeof v==="string"&&/^[0-9a-f]{64}$/.test(v);
 const positive=(v)=>Number.isSafeInteger(v)&&v>0;
 const timestamp=(v)=>{need(typeof v==="string"&&/^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,3})?Z$/.test(v),"INVALID_TIMESTAMP");const t=Date.parse(v);need(Number.isFinite(t),"INVALID_TIMESTAMP");return t};
 const keys=["customerId","quoteId","revision","checkoutHash","termsHash","returnsHash","noticeHash","amountCents","currency","expiresAt"];
 function validateContext(c,now){
  need(c&&id(c.customerId)&&id(c.quoteId),"INVALID_CONTEXT");
  need(positive(c.revision)&&positive(c.amountCents)&&c.currency==="ZAR","INVALID_CONTEXT");
  for(const k of ["checkoutHash","termsHash","returnsHash","noticeHash"])need(hash(c[k]),"INVALID_CONTEXT_HASH");
  const at=timestamp(now),expires=timestamp(c.expiresAt);
  need(at<expires,"QUOTE_EXPIRED");
  return at;
 }
 function matches(source,context){need(source&&typeof source==="object"&&!Array.isArray(source),"MISSING_POLICY_ACCEPTANCE");for(const k of keys)need(Object.prototype.hasOwnProperty.call(source,k)&&source[k]===context[k],"ACCEPTANCE_CONTEXT_CHANGED");}
 function captureAcceptance({context,presentation,acknowledgements,now}){
  const at=validateContext(context,now);
  matches(presentation,context);
  need(acknowledgements?.terms===true&&acknowledgements?.returns===true,"BOTH_POLICIES_REQUIRED");
  const record=Object.fromEntries(keys.map(k=>[k,context[k]]));
  return Object.freeze({...record,termsAccepted:true,returnsAccepted:true,acceptedAt:new Date(at).toISOString()});
 }
 function assertPayableAcceptance({context,record,now}){
  const at=validateContext(context,now);
  matches(record,context);
  need(record.termsAccepted===true&&record.returnsAccepted===true,"BOTH_POLICIES_REQUIRED");
  need(timestamp(record.acceptedAt)<=at,"ACCEPTANCE_FROM_FUTURE");
  return true;
 }
 return {captureAcceptance,assertPayableAcceptance};
}
export const {captureAcceptance,assertPayableAcceptance}=checkoutPolicyAcceptance();
