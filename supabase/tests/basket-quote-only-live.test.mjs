import {PGlite} from '@electric-sql/pglite';import {readFile} from 'node:fs/promises';import assert from 'node:assert/strict';
const db=new PGlite(),u=n=>'00000000-0000-4000-8000-'+String(n).padStart(12,'0');
try{
await db.exec("CREATE ROLE anon;CREATE ROLE authenticated;CREATE ROLE service_role;CREATE SCHEMA auth;CREATE SCHEMA gw_private;CREATE TABLE auth.users(id uuid PRIMARY KEY);CREATE TABLE public.products(id uuid PRIMARY KEY,public_sku text UNIQUE,name text,active boolean,specifications jsonb);CREATE TABLE public.orders(id uuid PRIMARY KEY);CREATE TABLE public.veyron_admin_users(user_id uuid PRIMARY KEY,role text,enabled boolean);CREATE TABLE gw_private.catalogue_transfer_parts_20261211(part_name text,payload text);GRANT SELECT,UPDATE ON public.products,public.veyron_admin_users TO service_role;");
await db.query('INSERT INTO auth.users VALUES($1),($2)',[u(1),u(2)]);await db.query("INSERT INTO public.veyron_admin_users VALUES($1,'owner',true),($2,'admin',false)",[u(3),u(4)]);
const fixture=[{public_sku:'GW-12345678',preview_reference:'GWTEST-1'},{public_sku:'GW-87654321',preview_reference:'GWTEST-2'}];
await db.query("INSERT INTO public.products VALUES($1,'GW-12345678','Fixture A',false,'{\"Catalogue reference\":\"GWTEST-1\"}'),($2,'GW-87654321','Fixture B',false,'{\"Catalogue reference\":\"GWTEST-2\"}'),($3,'GW-ABCDEF12','Unreviewed',true,'{}')",[u(10),u(11),u(12)]);
await db.query("INSERT INTO gw_private.catalogue_transfer_parts_20261211 VALUES('products-00.json',$1)",[JSON.stringify(fixture)]);
const sql=(await readFile('supabase/candidates/basket-quote-only-live.sql','utf8')).replace("(SELECT count(*) FROM gw_private.basket_quote_eligible_products)<>3726","(SELECT count(*) FROM gw_private.basket_quote_eligible_products)<>2");
await db.exec(sql);
await db.exec(await readFile('supabase/candidates/basket-quote-unavailable-line-extension.sql','utf8'));
assert.equal((await db.query('SELECT count(*)::int n FROM gw_private.basket_quote_eligible_products')).rows[0].n,2);
assert.equal((await db.query("SELECT count(*)::int n FROM pg_proc WHERE proname='gw_accept_basket_quote_candidate'")).rows[0].n,0);
await db.exec('SET ROLE service_role');
const rpc=async(name,args)=>(await db.query('SELECT public.'+name+'('+args.map((_,i)=>'$'+(i+1)).join(',')+') r',args)).rows[0].r;
const request=(items,key=u(20))=>rpc('gw_request_basket_quote_candidate',[u(1),key,'Fixture','fixture@example.invalid','0000000000',JSON.stringify(items)]);
const rq=await request(fixture.map(x=>({public_sku:x.public_sku,quantity:2})));assert.equal(rq.status,'REQUESTED');
assert.equal((await request(fixture.map(x=>({public_sku:x.public_sku,quantity:2})))).replay,true);
await assert.rejects(request([{public_sku:'GW-ABCDEF12',quantity:1}],u(21)),/no rows/i);
assert.equal((await rpc('gw_list_customer_baskets_candidate',[u(1),0])).length,1);
assert.deepEqual(await rpc('gw_list_customer_baskets_candidate',[u(2),0]),[]);
await assert.rejects(rpc('gw_read_basket_quote_candidate',[rq.request_id,u(2)]),/no rows/i);
await assert.rejects(rpc('gw_list_owner_baskets_candidate',[u(4),0]),/OWNER_REQUIRED/);
assert.equal((await rpc('gw_list_owner_baskets_candidate',[u(3),0])).length,1);
const detail=await rpc('gw_owner_basket_detail_candidate',[u(3),rq.request_id]);assert.equal(detail.lines.length,2);
const valid=new Date(Date.now()+86400000).toISOString(),expiry=new Date(Date.now()+2*86400000).toISOString();
const lines=detail.lines.map((x,i)=>({line_id:x.line_id,confirmed_quantity:i===0?2:0,unit_price:i===0?100:null,valid_until:valid}));
await assert.rejects(rpc('gw_issue_basket_quote_candidate',[rq.request_id,u(4),0,JSON.stringify(lines),expiry]),/OWNER_REQUIRED/);
await assert.rejects(rpc('gw_issue_basket_quote_candidate',[rq.request_id,u(3),0,JSON.stringify(lines.map(x=>({...x,unit_price:null}))),expiry]),/INVALID_REVIEWED_PRICE_OR_VALIDITY/);
assert.equal((await rpc('gw_issue_basket_quote_candidate',[rq.request_id,u(3),0,JSON.stringify(lines),expiry])).revision,1);
assert.equal((await rpc('gw_owner_basket_detail_candidate',[u(3),rq.request_id])).lines.find(x=>x.confirmed_quantity===0).unit_price,null);
const quote=await rpc('gw_read_basket_quote_candidate',[rq.request_id,u(1)]);assert.equal(quote.status,'SENT');assert.equal(quote.lines.find(x=>x.confirmed_quantity===0).unit_price,null);
assert.equal((await rpc('gw_issue_basket_quote_candidate',[rq.request_id,u(3),1,JSON.stringify(lines),expiry])).revision,2);
await db.exec('RESET ROLE');
assert.equal((await db.query('SELECT count(*)::int n FROM public.orders')).rows[0].n,0);
assert.equal((await db.query('SELECT count(*)::int n FROM public.products WHERE active=false')).rows[0].n,2);
for(const role of ['anon','authenticated']){await db.exec('SET ROLE '+role);await assert.rejects(rpc('gw_list_customer_baskets_candidate',[u(1),0]),/permission denied/i);await db.exec('RESET ROLE')}
console.log('QUOTE_ONLY_UNAVAILABLE_WITHOUT_PRICE_AND_OWNER_REVIEW_PASS');
}finally{await db.close()}
