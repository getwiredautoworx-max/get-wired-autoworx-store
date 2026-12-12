import {quoteOnly} from "../basket-quote-only/index.ts";
const config={url:"https://fixture.invalid",publicKey:"fixture-public",serverKey:"fixture-secret",legacyKey:true,enabled:true};
const req=(action:string,auth="Bearer test")=>new Request("https://fixture.invalid/quote",{method:"POST",headers:{Authorization:auth,"Content-Type":"application/json"},body:JSON.stringify({action})});
Deno.test("quote-only endpoint rejects order and payment paths before any upstream access",async()=>{let calls=0;const f:typeof fetch=async()=>{calls++;throw Error()};for(const action of ["accept","create_order","payment","release_collection","customer_orders","owner_payment"]){if((await quoteOnly(req(action),config,f)).status!==400)throw Error(action+" accepted")}if((await quoteOnly(req("request",""),config,f)).status!==401||calls!==0)throw Error("auth/write bypass")});
Deno.test("read-only customer quote list verifies identity before calling database",async()=>{let calls=0;const response=await quoteOnly(req("customer_quotes"),config,async(input,init)=>{calls++;if(String(input).endsWith("/auth/v1/user"))return Response.json({id:"00000000-0000-4000-8000-000000000001",email:"fixture@example.invalid",email_confirmed_at:"2026-12-10T00:00:00Z"});const b=JSON.parse(String(init?.body));if(b.p_customer!=="00000000-0000-4000-8000-000000000001")throw Error("bad identity");return Response.json([])});if(response.status!==200||calls!==2)throw Error("quote read failed")});

Deno.test("owner unavailable line sends null, confirmed quantity requires positive cents",async()=>{
 const id="00000000-0000-4000-8000-000000000001",line="00000000-0000-4000-8000-000000000002",valid="2099-01-01T00:00:00Z";
 let rpcCalls=0;
 const f:typeof fetch=async(input,init)=>{if(String(input).endsWith("/auth/v1/user"))return Response.json({id,email:"fixture@example.invalid",email_confirmed_at:"2026-12-10T00:00:00Z"});rpcCalls++;const b=JSON.parse(String(init?.body));if(b.p_confirmations[0].unit_price!==null)throw Error("invented price");return Response.json({quote_id:id,revision:1})};
 const make=(qty:number,price:number|null)=>new Request("https://fixture.invalid/quote",{method:"POST",headers:{Authorization:"Bearer fixture","Content-Type":"application/json"},body:JSON.stringify({action:"owner_issue",request_id:id,expected_revision:0,valid_until:valid,confirmations:[{line_id:line,confirmed_quantity:qty,unit_price_cents:price,valid_until:valid}]})});
 if((await quoteOnly(make(0,null),config,f)).status!==200||rpcCalls!==1)throw Error("unavailable line rejected");
 if((await quoteOnly(make(1,null),config,f)).status!==400||(await quoteOnly(make(1,0),config,f)).status!==400||rpcCalls!==1)throw Error("available unpriced line accepted");
});
