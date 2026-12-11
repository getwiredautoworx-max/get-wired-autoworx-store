import {handleBasketPortal,type BasketConfig} from "../_shared/basket-quote-portal.ts";
const allowed=new Set(["customer_orders","order_detail"]);
const headers={"Access-Control-Allow-Origin":"*","Access-Control-Allow-Headers":"authorization, x-client-info, apikey, content-type","Access-Control-Allow-Methods":"POST, OPTIONS","Cache-Control":"no-store","Content-Type":"application/json"};
const reply=(body:unknown,status:number)=>new Response(JSON.stringify(body),{status,headers});
function key(name:string){const raw=Deno.env.get(name)||"";try{const parsed=JSON.parse(raw);return typeof parsed==="string"?parsed:typeof parsed?.default==="string"?parsed.default:""}catch{return raw}}
function config():BasketConfig{
 const modern=key("SUPABASE_SECRET_KEYS");
 return {url:Deno.env.get("SUPABASE_URL")||"",publicKey:key("SUPABASE_PUBLISHABLE_KEYS")||Deno.env.get("SUPABASE_PUBLISHABLE_KEY")||Deno.env.get("SUPABASE_ANON_KEY")||"",serverKey:modern||Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")||"",legacyKey:!modern,enabled:true};
}
Deno.serve(async(req)=>{
 if(req.method==="OPTIONS")return new Response(null,{status:204,headers});
 if(req.method!=="POST")return reply({error:"Method not allowed"},405);
 if(!/^Bearer\s+\S+$/i.test(req.headers.get("Authorization")||""))return reply({error:"Sign in to your account."},401);
 let body;try{const raw=await req.clone().text();if(raw.length>4096)throw Error();body=JSON.parse(raw)}catch{return reply({error:"Invalid request."},400)}
 if(!body||!allowed.has(body.action))return reply({error:"This endpoint is read-only."},400);
 return handleBasketPortal(req,config());
});
