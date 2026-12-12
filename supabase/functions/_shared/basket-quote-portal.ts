// Feature-gated review candidate. No production activation.
import {validateCustomerSession} from "./customer-auth.ts";
import {acceptBasketQuote} from "./basket-quote-acceptance.ts";
export type BasketConfig={url:string;publicKey:string;serverKey:string;legacyKey:boolean;enabled:boolean};
const UUID=/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
const SKU=/^GW-[A-Z0-9]{8}$/;
const cors={"Access-Control-Allow-Origin":"*","Access-Control-Allow-Headers":"authorization, x-client-info, apikey, content-type","Access-Control-Allow-Methods":"POST, OPTIONS","Cache-Control":"no-store"};
const reply=(x:unknown,status=200)=>new Response(JSON.stringify(x),{status,headers:{...cors,"Content-Type":"application/json"}});
const uuid=(x:unknown):x is string=>typeof x==="string"&&UUID.test(x);
const integer=(x:unknown,min:number,max:number):x is number=>typeof x==="number"&&Number.isSafeInteger(x)&&x>=min&&x<=max;
const str=(x:unknown,min:number,max:number):x is string=>typeof x==="string"&&x.trim().length>=min&&x.trim().length<=max;
type Obj=Record<string,unknown>;
const object=(x:unknown):x is Obj=>!!x&&typeof x==="object"&&!Array.isArray(x);
const keys=(x:Obj,names:string[])=>Object.fromEntries(names.filter(k=>Object.hasOwn(x,k)).map(k=>[k,x[k]]));
const summaryKeys=["request_id","quote_id","revision","status","created_at","expires_at","order_id","replay","line_count"];
const orderKeys=["order_id","order_number","created_at","subtotal","packaging_fee","delivery_fee","total","payment_status","order_status","delivery_method"];
const lineKeys=["line_id","sku","product_name","requested_quantity","confirmed_quantity","unit_price","valid_until"];
const orderLineKeys=["sku","product_name","quantity","unit_price","line_total"];
function clean(x:unknown,names:string[],nested?:{field:string;names:string[]}):Obj{
 if(!object(x))throw Error("Bad RPC response");
 const out=keys(x,names);
 if(nested&&Array.isArray(x[nested.field]))out[nested.field]=(x[nested.field] as unknown[]).map(z=>clean(z,nested.names));
 return out;
}
export async function handleBasketPortal(req:Request,config:BasketConfig,fetcher:typeof fetch=fetch):Promise<Response>{
 if(req.method==="OPTIONS")return new Response(null,{status:204,headers:cors});
 if(req.method!=="POST")return reply({error:"Method not allowed"},405);
 if(!config.enabled||!config.url||!config.publicKey||!config.serverKey)return reply({error:"Basket quotation service is not enabled."},503);
 let body:Obj;
 try{const text=await req.clone().text();if(text.length>100000)throw Error();const x=JSON.parse(text);if(!object(x))throw Error();body=x}catch{return reply({error:"Invalid request."},400)}
 if(body.action==="accept")return acceptBasketQuote(req,config,fetcher);
 const session=await validateCustomerSession(config.url,config.publicKey,req.headers.get("Authorization")||"",fetcher);
 if(!session.ok)return reply({error:session.message,code:session.code},session.status);
 if(!uuid(session.user.id))return reply({error:"Invalid session identity."},401);
 const actor=session.user.id;
 const headers:Record<string,string>={apikey:config.serverKey,"Content-Type":"application/json"};
 if(config.legacyKey)headers.Authorization="Bearer "+config.serverKey;
 let rpc="",args:Obj={},allowed=summaryKeys,nested:{field:string;names:string[]}|undefined,list=false;
 const invalid=()=>reply({error:"Invalid quotation or order details."},400);
 const offset=body.offset??0;
 switch(body.action){
 case "request":{
  if(!uuid(body.request_key)||!str(body.customer_name,2,150)||!str(body.customer_phone,5,40)||!Array.isArray(body.items)||body.items.length<1||body.items.length>100)return invalid();
  const seen=new Set<string>(),items=[];
  for(const v of body.items){if(!object(v)||typeof v.public_sku!=="string"||!SKU.test(v.public_sku)||!integer(v.quantity,1,99)||seen.has(v.public_sku))return invalid();seen.add(v.public_sku);items.push({public_sku:v.public_sku,quantity:v.quantity});}
  rpc="gw_request_basket_quote_candidate";args={p_customer:actor,p_request_key:body.request_key,p_name:body.customer_name.trim(),p_email:session.user.email,p_phone:body.customer_phone.trim(),p_items:items};break;
 }
 case "read":if(!uuid(body.request_id))return invalid();rpc="gw_read_basket_quote_candidate";args={p_request:body.request_id,p_customer:actor};nested={field:"lines",names:lineKeys};break;
 case "customer_quotes":if(!integer(offset,0,10000))return invalid();rpc="gw_list_customer_baskets_candidate";args={p_customer:actor,p_offset:offset};list=true;break;
 case "customer_orders":if(!integer(offset,0,10000))return invalid();rpc="gw_list_customer_orders_candidate";args={p_customer:actor,p_offset:offset};allowed=orderKeys;list=true;break;
 case "order_detail":if(!uuid(body.order_id))return invalid();rpc="gw_customer_order_detail_candidate";args={p_customer:actor,p_order:body.order_id};allowed=orderKeys;nested={field:"items",names:orderLineKeys};break;
 case "owner_quotes":if(!integer(offset,0,10000))return invalid();rpc="gw_list_owner_baskets_candidate";args={p_staff:actor,p_offset:offset};allowed=[...summaryKeys,"customer_name"];list=true;break;
 case "owner_detail":if(!uuid(body.request_id))return invalid();rpc="gw_owner_basket_detail_candidate";args={p_staff:actor,p_request:body.request_id};allowed=[...summaryKeys,"customer_name","customer_email","customer_phone"];nested={field:"lines",names:lineKeys};break;
 case "owner_issue":{
  if(!uuid(body.request_id)||!integer(body.expected_revision,0,1000000)||typeof body.valid_until!=="string"||!Number.isFinite(Date.parse(body.valid_until))||!Array.isArray(body.confirmations)||body.confirmations.length<1||body.confirmations.length>100)return invalid();
  const seen=new Set<string>(),items=[];
  for(const v of body.confirmations){
   if(!object(v)||!uuid(v.line_id)||seen.has(v.line_id.toLowerCase())||!integer(v.confirmed_quantity,0,99)||(v.confirmed_quantity===0?(v.unit_price_cents!=null&&!integer(v.unit_price_cents,1,100000000)):!integer(v.unit_price_cents,1,100000000))||typeof v.valid_until!=="string"||!Number.isFinite(Date.parse(v.valid_until)))return invalid();
   seen.add(v.line_id.toLowerCase());items.push({line_id:v.line_id,confirmed_quantity:v.confirmed_quantity,unit_price:v.confirmed_quantity===0?null:Number(v.unit_price_cents)/100,valid_until:v.valid_until});
  }
  rpc="gw_issue_basket_quote_candidate";args={p_staff:actor,p_request:body.request_id,p_expected_revision:body.expected_revision,p_confirmations:items,p_valid_until:body.valid_until};break;
 }
 default:return reply({error:"Unknown basket action."},400);
 }
 try{
  const res=await fetcher(config.url.replace(/\/+$/,"")+"/rest/v1/rpc/"+rpc,{method:"POST",headers,body:JSON.stringify(args)});
  if(!res.ok){const e=await res.json().catch(()=>null);if(e?.message==="OWNER_REQUIRED")return reply({error:"Owner or admin authorization required."},403);if(e?.code==="P0002")return reply({error:"Quotation or order not found."},404);return reply({error:"Quotation or order could not be processed. Please refresh or contact us."},409)}
  const data=await res.json();
  if(list){if(!Array.isArray(data))throw Error("Bad list");return reply({items:data.map(x=>clean(x,allowed))})}
  return reply(clean(data,allowed,nested));
 }catch{return reply({error:"Quotation service unavailable."},503)}
}
