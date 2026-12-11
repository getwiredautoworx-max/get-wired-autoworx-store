import {handleBasketPortal} from "./basket-quote-portal.ts";
const cfg={url:"https://fixture.invalid",publicKey:"public-test",serverKey:"server-test",legacyKey:true,enabled:true};
const u=(n:number)=>"00000000-0000-4000-8000-"+String(n).padStart(12,"0");
const auth={id:u(1),email:"verified@example.invalid",email_confirmed_at:"2026-12-10T00:00:00Z"};
const req=(body:unknown)=>new Request(cfg.url+"/basket",{method:"POST",headers:{Authorization:"Bearer fixture","Content-Type":"application/json"},body:JSON.stringify(body)});
const check=(condition:unknown,msg:string)=>{if(!condition)throw Error(msg)};
const send=(body:unknown,fetcher:typeof fetch)=>handleBasketPortal(req(body),cfg,fetcher);
Deno.test("request uses verified identity and canonical basket only",async()=>{
 let calls=0;const res=await send({action:"request",customer_id:u(2),customer_email:"spoof@example.invalid",request_key:u(4),customer_name:" Fixture ",customer_phone:"0000000000",items:[{public_sku:"GW-12345678",quantity:2,price:1}]},async(input,init)=>{
 calls++;if(String(input).endsWith("/auth/v1/user"))return Response.json(auth);
 check(String(input).endsWith("/gw_request_basket_quote_candidate"),"wrong RPC");const b=JSON.parse(String(init?.body));check(b.p_customer===u(1)&&b.p_email===auth.email&&b.p_name==="Fixture","identity spoof");
 check(b.p_items[0].quantity===2&&!Object.hasOwn(b.p_items[0],"price"),"client price forwarded");return Response.json({request_id:u(10),status:"REQUESTED",supplier_cost:100,server_key:"secret"})
 });const data=await res.json();check(res.status===200&&calls===2&&data.request_id===u(10)&&!data.supplier_cost&&!data.server_key,"response leak");
});
Deno.test("owner actions use verified staff ID and deny non-owner",async()=>{
 const res=await send({action:"owner_issue",staff_id:u(99),request_id:u(10),expected_revision:1,valid_until:"2026-12-17T00:00:00Z",confirmations:[{line_id:u(11),confirmed_quantity:1,unit_price_cents:12345,valid_until:"2026-12-16T00:00:00Z",supplier_cost:1}]},async(input,init)=>{
 if(String(input).endsWith("/auth/v1/user"))return Response.json(auth);
 const b=JSON.parse(String(init?.body));check(b.p_staff===u(1)&&b.p_confirmations[0].unit_price===123.45&&!Object.hasOwn(b.p_confirmations[0],"supplier_cost"),"owner spoof or bad price");
 return Response.json({message:"OWNER_REQUIRED",details:"private"}, {status:400});
 });check(res.status===403&&!(await res.text()).includes("private"),"owner denial failed");
});
Deno.test("history and detail are identity-bound; private values stripped",async()=>{
 for(const action of ["customer_quotes","customer_orders","order_detail","read","owner_quotes","owner_detail"]){
 const res=await send({action,customer_id:u(77),staff_id:u(88),request_id:u(12),order_id:u(13)},async(input,init)=>{
 if(String(input).endsWith("/auth/v1/user"))return Response.json(auth);
 const b=JSON.parse(String(init?.body));check((b.p_customer??b.p_staff)===u(1),"identity not bound");
 const item={order_id:u(13),request_id:u(12),status:"ACCEPTED",supplier_cost:5,items:[{sku:"GW-12345678",quantity:1,supplier_cost:2}],lines:[{line_id:u(14),sku:"GW-12345678",unit_price:10,supplier_cost:1}]};
 return Response.json(action.endsWith("quotes")||action==="customer_orders"?[item]:item);
 });const data=await res.text();check(res.status===200&&!data.includes("supplier_cost"),"private response");
 }
});
Deno.test("disabled, invalid session, duplicate SKU, fractional price and unknown action fail closed",async()=>{
 const base={action:"request",request_key:u(4),customer_name:"Fixture",customer_phone:"0000000000",items:[{public_sku:"GW-12345678",quantity:1},{public_sku:"GW-12345678",quantity:2}]};
 let calls=0;const authOnly:typeof fetch=async()=>{calls++;return Response.json(auth)};
 check((await handleBasketPortal(req(base),{...cfg,enabled:false},authOnly)).status===503&&calls===0,"disabled called API");
 check((await send(base,async()=>new Response("denied",{status:401}))).status===401,"auth bypass");
 check((await send(base,authOnly)).status===400,"duplicate SKU");
 check((await send({action:"owner_issue",request_id:u(10),expected_revision:0,valid_until:"2026-12-17T00:00:00Z",confirmations:[{line_id:u(11),confirmed_quantity:1,unit_price_cents:1.5,valid_until:"2026-12-16T00:00:00Z"}]},authOnly)).status===400,"fractional cents accepted");
 check((await send({action:"not_allowed"},authOnly)).status===400&&calls===3,"invalid action hit RPC");
});
Deno.test("missing order response hides DB details and acceptance requires both policies",async()=>{
 const res=await send({action:"order_detail",order_id:u(12)},async(input)=>String(input).endsWith("/auth/v1/user")?Response.json(auth):Response.json({code:"P0002",message:"private SQL"},{status:400}));
 check(res.status===404&&!(await res.text()).includes("private"),"DB leak");
 const denied=await send({action:"accept",terms_accepted:false},async()=>Response.json(auth));check(denied.status===400,"policy bypass");
});
