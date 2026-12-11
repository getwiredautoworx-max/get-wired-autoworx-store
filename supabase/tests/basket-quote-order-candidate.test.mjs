import { PGlite } from '@electric-sql/pglite';
import {readFile} from 'node:fs/promises';
import assert from 'node:assert/strict';
import {collectionDigest} from '../functions/_shared/secure-collection.mjs';
const db=new PGlite(),u=n=>'00000000-0000-4000-8000-'+String(n).padStart(12,'0');
const cust=u(1),other=u(2),owner=u(3),staff=u(4),collector=u(5),appt=u(6),issuance=u(7),q=u(10),q2=u(11),a=u(20),b=u(21),rate=u(30),p1=u(40),p2=u(41);
const policy='GW-TERMS-RETURNS-2026-12-10-165770c3-4dbe5daf';
try{
await db.exec(`CREATE ROLE anon;CREATE ROLE authenticated;CREATE ROLE service_role;CREATE SCHEMA auth;CREATE TABLE auth.users(id uuid PRIMARY KEY);
CREATE TABLE public.products(id uuid PRIMARY KEY,public_sku text,active boolean);
CREATE TABLE public.customers(id uuid PRIMARY KEY DEFAULT gen_random_uuid(),auth_user_id uuid REFERENCES auth.users(id),name text NOT NULL,email text,phone text);
CREATE UNIQUE INDEX customers_auth_user_id_uidx ON public.customers(auth_user_id) WHERE auth_user_id IS NOT NULL;
CREATE TABLE public.orders(id uuid PRIMARY KEY DEFAULT gen_random_uuid(),order_number bigint GENERATED ALWAYS AS IDENTITY,customer_id uuid REFERENCES public.customers(id),created_at timestamptz DEFAULT now(),customer_name text,customer_email text,customer_phone text,delivery_address text,subtotal numeric,packaging_fee numeric,delivery_fee numeric,total numeric,payment_method text,payment_reference text,payment_status text,order_status text,delivery_method text,delivery_quote jsonb,policy_acknowledged_at timestamptz,policy_version text,policy_acknowledged_by uuid,terms_accepted boolean,returns_accepted boolean,updated_at timestamptz);
CREATE TABLE public.order_items(id uuid PRIMARY KEY DEFAULT gen_random_uuid(),order_id uuid REFERENCES public.orders(id),product_id uuid,sku text,product_name text,quantity integer,unit_price numeric,line_total numeric);
CREATE TABLE public.veyron_admin_users(user_id uuid PRIMARY KEY,role text,enabled boolean);
GRANT SELECT,INSERT,UPDATE ON public.orders,public.order_items,public.customers TO service_role;GRANT SELECT,UPDATE ON public.products,public.veyron_admin_users TO service_role;GRANT USAGE,SELECT ON ALL SEQUENCES IN SCHEMA public TO service_role;`);
await db.query('INSERT INTO auth.users VALUES($1),($2)',[cust,other]);
await db.query("INSERT INTO public.veyron_admin_users VALUES($1,'owner',true),($2,'admin',true)",[owner,staff]);
await db.query("INSERT INTO public.products VALUES($1,'GW-12345678',true),($2,'GW-87654321',true)",[p1,p2]);
for(const file of ['basket-quote-order.sql','payment-collection-transaction.sql'])await db.exec(await readFile('supabase/candidates/'+file,'utf8'));
for(const id of [q,q2]){
 await db.query("INSERT INTO gw_private.basket_quotes(id,customer_id,revision,status,issued_at,expires_at,customer_name,customer_email,customer_phone) VALUES($1,$2,1,'SENT',now(),now()+interval '6 days','Fixture','fixture@example.invalid','0000000000')",[id,cust]);
 for(const [line,prod,sku,price] of [[a,p1,'GW-12345678',100],[b,p2,'GW-87654321',200]])await db.query("INSERT INTO gw_private.basket_quote_lines VALUES($1,1,$2,$3,$4,'Fixture part',3,2,$5,now()+interval '2 days')",[id,line,prod,sku,price]);
}
const selection=[{line_id:a,quantity:2},{line_id:b,quantity:1}];
await db.query("INSERT INTO gw_private.basket_delivery_rates VALUES($1,1,$2,$3::jsonb,'Fixture delivery address',85,now()+interval '1 hour')",[q2,rate,JSON.stringify(selection)]);
const accept=async({id=q,revision=1,customer=cust,items=selection,method='pickup',rateId=null,total=400,terms=true,returns=true}={})=>(await db.query("SELECT public.gw_accept_basket_quote_candidate($1,$2,$3,$4::jsonb,$5,$6,$7,$8,$9,$10) AS r",[id,revision,customer,JSON.stringify(items),method,rateId,total,policy,terms,returns])).rows[0].r;
await db.exec('SET ROLE service_role');
await assert.rejects(accept({terms:false}),/POLICY_OR_IDENTITY_REQUIRED/);
await assert.rejects(accept({customer:other}),/no rows/i);
await assert.rejects(accept({revision:2}),/SUPERSEDED_QUOTE/);
await assert.rejects(accept({items:[{line_id:a,quantity:3}]}),/CONFIRMATION_REQUIRED/);
await assert.rejects(accept({items:[selection[0],selection[0]]}),/DUPLICATE_LINE/);
await assert.rejects(accept({total:1}),/TOTAL_CHANGED/);
const first=await accept();assert.equal(Number(first.total),400);assert.equal(first.packaging_fee,0);
const replay=await accept({items:[...selection].reverse()});assert.equal(replay.order_id,first.order_id);assert.equal(replay.replay,true);
await assert.rejects(accept({items:[selection[0]],total:200}),/ACCEPTANCE_CHANGED/);
await assert.rejects(db.query("UPDATE gw_private.basket_quote_lines SET unit_price=1 WHERE quote_id=$1",[q]),/QUOTE_LOCKED/);
await assert.rejects(accept({id:q2,items:[selection[0]],method:'delivery',rateId:rate,total:355}),/DELIVERY_REQUOTE_REQUIRED/);
const delivery=await accept({id:q2,method:'delivery',rateId:rate,total:590});assert.equal(delivery.packaging_fee,105);assert.equal(delivery.delivery_fee,85);
const saved=(await db.query('SELECT * FROM public.orders WHERE id=$1',[first.order_id])).rows[0];
assert.equal(saved.terms_accepted,true);assert.equal(saved.returns_accepted,true);assert.equal(saved.policy_acknowledged_by,cust);
const pay=async(amount)=>(await db.query("SELECT public.gw_record_verified_payment_candidate($1,'BANK_CLEARED','fixture-bank-ref',$2,$3) r",[first.order_id,saved.payment_reference,amount])).rows[0].r;
await assert.rejects(pay(399),/PAYMENT_MISMATCH/);assert.equal((await pay(400)).verified,true);assert.equal((await pay(400)).replay,true);
const secret=new Uint8Array(32).fill(11),pin='012345',digest=await collectionDigest({secret,orderId:first.order_id,collectorId:collector,appointmentId:appt,issuanceId:issuance,pin});
await db.query("UPDATE public.orders SET order_status='ready_for_collection' WHERE id=$1",[first.order_id]);
await db.query("INSERT INTO gw_private.collection_authorizations(order_id,collector_id,appointment_id,issuance_id,pin_digest,approved_by,appointment_start,appointment_end,expires_at,hold,fraud_cleared) VALUES($1,$2,$3,$4,decode($5,'hex'),$6,now()-interval '5 min',now()+interval '1 hour',now()+interval '30 min',false,true)",[first.order_id,collector,appt,issuance,digest,owner]);
const release=async(d)=>(await db.query("SELECT public.gw_release_collection_candidate($1,$2,$3,$4,$5,clock_timestamp(),decode($6,'hex')) r",[first.order_id,staff,collector,appt,issuance,d])).rows[0].r;
assert.equal((await release('aa'.repeat(32))).released,false);assert.equal((await release(digest)).released,true);
await assert.rejects(release(digest),/ORDER_NOT_READY|PASS_NOT_ACTIVE/);
assert.equal((await db.query('SELECT count(*)::int n FROM public.order_items WHERE order_id=$1',[first.order_id])).rows[0].n,2);
await db.exec('RESET ROLE');
for(const role of ['anon','authenticated']){await db.exec('SET ROLE '+role);await assert.rejects(accept(),/permission denied/i);await assert.rejects(db.query('SELECT * FROM gw_private.basket_quotes'),/permission denied/i);await db.exec('RESET ROLE')}
console.log('BASKET_QUOTE_PAYMENT_COLLECTION_INTEGRATION_PASS');
}finally{await db.close()}
