import { acceptBasketQuote } from "./basket-quote-acceptance.ts";
const config={url:"https://fixture.invalid",publicKey:"fixture-public",serverKey:"fixture-secret",legacyKey:true};
const u=(n:number)=>"00000000-0000-4000-8000-"+String(n).padStart(12,"0");
const base={quote_id:u(10),revision:1,expected_total_cents:40000,terms_accepted:true,returns_accepted:true,policy_version:"GW-TERMS-RETURNS-2026-12-10-165770c3-4dbe5daf",fulfilment:"pickup",items:[{line_id:u(20),quantity:2},{line_id:u(21),quantity:1}]};
function check(x:unknown,label:string){if(!x)throw Error(label)}
function request(body:unknown,auth="Bearer verified"){return new Request("https://fixture.invalid/basket",{method:"POST",headers:{Authorization:auth,"Content-Type":"application/json"},body:JSON.stringify(body)})}
Deno.test("authenticated acceptance forwards only canonical line identities and server-derived customer",async()=>{
 let calls=0;
 const fetcher:typeof fetch=async(input,init)=>{
  calls++;if(String(input).endsWith("/auth/v1/user"))return Response.json({id:u(1),email:"fixture@example.invalid",email_confirmed_at:"2026-12-10T00:00:00Z"});
  const headers=new Headers(init?.headers);check(headers.get("Authorization")==="Bearer fixture-secret","server key missing");
  const p=JSON.parse(String(init?.body));check(p.p_customer===u(1),"spoofed customer");check(p.p_expected_total===400,"wrong cents");check(p.p_selection.length===2&&!p.p_selection[0].unit_price,"client price forwarded");
  return Response.json({order_id:u(30),total:400,order_number:22,supplier_cost:100,payment_link:"https://fake.invalid"});
 };
 const res=await acceptBasketQuote(request({...base,customer_id:u(2),items:[{...base.items[0],unit_price:1},base.items[1]]}),config,fetcher);const data=await res.json();
 check(res.status===200&&calls===2&&data.total===400&&data.payment_link===null&&!data.supplier_cost,"unsafe response");
});
Deno.test("missing policy, duplicate lines, invalid delivery and spoofed total never reach RPC",async()=>{
 let calls=0;const fetcher:typeof fetch=async()=>{calls++;return Response.json({id:u(1),email:"fixture@example.invalid",email_confirmed_at:"2026-12-10T00:00:00Z"})};
 for(const body of [{...base,returns_accepted:false},{...base,items:[base.items[0],base.items[0]]},{...base,fulfilment:"delivery"},{...base,expected_total_cents:1.5}]){
  const res=await acceptBasketQuote(request(body),config,fetcher);check(res.status===400,"bad request accepted");
 }
 check(calls===4,"RPC called for invalid request");
});
Deno.test("unverified auth and DB errors fail closed without private error details",async()=>{
 const denied=await acceptBasketQuote(request(base),config,async()=>new Response("denied",{status:401}));check(denied.status===401,"auth bypass");
 const rejected=await acceptBasketQuote(request(base),config,async(input)=>String(input).endsWith("/auth/v1/user")?Response.json({id:u(1),email:"fixture@example.invalid",email_confirmed_at:"2026-12-10T00:00:00Z"}):new Response("private DB error",{status:400}));
 check(rejected.status===409&&!(await rejected.text()).includes("private DB error"),"DB error leak");
});
