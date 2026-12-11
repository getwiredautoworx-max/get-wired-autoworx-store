// Live quote-only endpoint; no acceptance, purchase, payment or fulfilment actions.
import {handleBasketPortal,type BasketConfig} from "../_shared/basket-quote-portal.ts";
const permitted=new Set(["request","read","customer_quotes","owner_quotes","owner_detail","owner_issue"]);
const cors={"Access-Control-Allow-Origin":"*","Access-Control-Allow-Headers":"authorization, x-client-info, apikey, content-type","Access-Control-Allow-Methods":"POST, OPTIONS","Cache-Control":"no-store","Content-Type":"application/json"};
const json=(body:unknown,status:number)=>new Response(JSON.stringify(body),{status,headers:cors});
export async function quoteOnly(req:Request,config:BasketConfig,fetcher:typeof fetch=fetch){
 if(req.method==="OPTIONS")return new Response(null,{status:204,headers:cors});
 if(req.method!=="POST")return json({error:"Method not allowed"},405);
 if(!/^Bearer\s+\S+$/i.test(req.headers.get("Authorization")||""))return json({error:"Sign in to request or review a quotation."},401);
 let b;try{const raw=await req.clone().text();if(raw.length>100000)throw Error();b=JSON.parse(raw)}catch{return json({error:"Invalid request."},400)}
 if(!b||!permitted.has(b.action))return json({error:"Only quotation request and review actions are available. Purchase and payment are not enabled."},400);
 return handleBasketPortal(req,config,fetcher);
}
function key(name:string){const raw=Deno.env.get(name)||"";try{const parsed=JSON.parse(raw);return typeof parsed==="string"?parsed:typeof parsed?.default==="string"?parsed.default:""}catch{return raw}}
function config():BasketConfig{const modern=key("SUPABASE_SECRET_KEYS");return {url:Deno.env.get("SUPABASE_URL")||"",publicKey:key("SUPABASE_PUBLISHABLE_KEYS")||Deno.env.get("SUPABASE_PUBLISHABLE_KEY")||Deno.env.get("SUPABASE_ANON_KEY")||"",serverKey:modern||Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")||"",legacyKey:!modern,enabled:true}}
if(import.meta.main)Deno.serve(req=>quoteOnly(req,config()));
