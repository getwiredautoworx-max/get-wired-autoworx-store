// Review-only adapter; the candidate RPC must not be deployed before approval.
// Authenticated customer identity is derived from the existing verified session, never the request body.
import { validateCustomerSession } from "./customer-auth.ts";
const POLICY="GW-TERMS-RETURNS-2026-12-10-165770c3-4dbe5daf";
const UUID=/^[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}$/i;
const CORS={"Access-Control-Allow-Origin":"*","Access-Control-Allow-Headers":"authorization, x-client-info, apikey, content-type","Access-Control-Allow-Methods":"POST, OPTIONS","Cache-Control":"no-store"};
const json=(body:unknown,status=200)=>new Response(JSON.stringify(body),{status,headers:{...CORS,"Content-Type":"application/json"}});
type Config={url:string,publicKey:string,serverKey:string,legacyKey:boolean};
type Selection={line_id:string,quantity:number};
export async function acceptBasketQuote(req:Request,config:Config,fetcher:typeof fetch=fetch):Promise<Response>{
 if(req.method==="OPTIONS")return new Response(null,{status:204,headers:CORS});
 if(req.method!=="POST")return json({error:"Method not allowed"},405);
 if(!config.url||!config.publicKey||!config.serverKey)return json({error:"Quotation service is not configured."},503);
 const session=await validateCustomerSession(config.url,config.publicKey,req.headers.get("Authorization")||"",fetcher);
 if(!session.ok)return json({error:session.message,code:session.code},session.status);
 let body:Record<string,unknown>;
 try{body=await req.json();if(!body||typeof body!=="object"||Array.isArray(body))throw Error()}catch{return json({error:"Invalid quotation acceptance."},400)}
 if(body.terms_accepted!==true||body.returns_accepted!==true||body.policy_version!==POLICY)return json({error:"Please accept both current purchase policies."},400);
 if(typeof body.quote_id!=="string"||!UUID.test(body.quote_id)||!Number.isSafeInteger(body.revision)||Number(body.revision)<1||!Number.isSafeInteger(body.expected_total_cents)||Number(body.expected_total_cents)<=0)return json({error:"Invalid quotation identity or total."},400);
 const method=body.fulfilment;
 const rate=body.delivery_rate_id??null;
 if((method!=="pickup"&&method!=="delivery")||(method==="pickup"&&rate!==null)||(method==="delivery"&&(typeof rate!=="string"||!UUID.test(rate))))return json({error:"Invalid fulfilment selection."},400);
 if(!Array.isArray(body.items)||body.items.length<1||body.items.length>100)return json({error:"Invalid selection."},400);
 const seen=new Set<string>(),items:Selection[]=[];
 for(const row of body.items){if(!row||typeof row!=="object"||typeof row.line_id!=="string"||!UUID.test(row.line_id)||!Number.isInteger(row.quantity)||row.quantity<1||row.quantity>99||seen.has(row.line_id.toLowerCase()))return json({error:"Invalid or duplicate quotation line."},400);seen.add(row.line_id.toLowerCase());items.push({line_id:row.line_id.toLowerCase(),quantity:row.quantity});}
 const headers:Record<string,string>={apikey:config.serverKey,"Content-Type":"application/json"};
 if(config.legacyKey)headers.Authorization="Bearer "+config.serverKey;
 try{
  const res=await fetcher(config.url.replace(/\/+$/,"")+"/rest/v1/rpc/gw_accept_basket_quote_candidate",{method:"POST",headers,body:JSON.stringify({p_quote:body.quote_id,p_revision:body.revision,p_customer:session.user.id,p_selection:items,p_method:method,p_rate:rate,p_expected_total:Number(body.expected_total_cents)/100,p_policy:POLICY,p_terms:true,p_returns:true})});
  if(!res.ok)return json({error:"Quotation changed, expired or unavailable. Refresh your quotation before continuing."},409);
  const order=await res.json();if(!order||typeof order.order_id!=="string"||!UUID.test(order.order_id)||!Number.isFinite(Number(order.total)))return json({error:"Order confirmation unavailable."},502);
  // Explicit allowlist: no supplier details, raw DB errors, internal costs or unverified payment URL.
  return json({order_id:order.order_id,order_number:order.order_number??null,total:Number(order.total),subtotal:order.subtotal??null,packaging_fee:order.packaging_fee??null,delivery_fee:order.delivery_fee??null,replay:order.replay===true,payment_link:null});
 }catch{return json({error:"Quotation service unavailable."},503)}
}
