import "jsr:@supabase/functions-js/edge-runtime.d.ts";
import {handleBasketPortal,type BasketConfig} from "../_shared/basket-quote-portal.ts";
function config():BasketConfig{
 let serverKey="",legacyKey=true;
 const keys=Deno.env.get("SUPABASE_SECRET_KEYS");
 if(keys){try{const x=JSON.parse(keys);serverKey=typeof x==="string"?x:typeof x?.default==="string"?x.default:""}catch{serverKey=keys}if(serverKey)legacyKey=false}
 if(!serverKey)serverKey=Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")||"";
 return {url:Deno.env.get("SUPABASE_URL")||"",publicKey:Deno.env.get("SUPABASE_ANON_KEY")||Deno.env.get("SUPABASE_PUBLISHABLE_KEY")||"",serverKey,legacyKey,enabled:Deno.env.get("GW_BASKET_TRADING_ENABLED")==="true"};
}
Deno.serve(req=>handleBasketPortal(req,config()));
