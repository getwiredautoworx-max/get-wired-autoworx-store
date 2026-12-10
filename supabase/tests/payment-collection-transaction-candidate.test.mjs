import {PGlite} from '@electric-sql/pglite';
import {readFile} from 'node:fs/promises';
import assert from 'node:assert/strict';
const db=new PGlite();
const u=n=>'00000000-0000-4000-8000-'+String(n).padStart(12,'0');
const owner=u(1),staff=u(2),outsider=u(3),collector=u(4),appt=u(5),issue=u(6);
const order=u(10),second=u(11),third=u(12);
const good='ab'.repeat(32),bad='cd'.repeat(32);
try {
 await db.exec("CREATE ROLE anon; CREATE ROLE authenticated; CREATE ROLE service_role; CREATE TABLE public.orders(id uuid primary key,payment_reference text,total numeric,payment_status text,order_status text,delivery_method text,updated_at timestamptz); CREATE TABLE public.order_items(id uuid primary key default gen_random_uuid(),order_id uuid,sku text,quantity integer,unit_price numeric); CREATE TABLE public.veyron_admin_users(user_id uuid primary key,role text,enabled boolean); GRANT SELECT,UPDATE ON public.orders TO service_role; GRANT SELECT ON public.order_items TO service_role; GRANT SELECT,UPDATE ON public.veyron_admin_users TO service_role;");
 await db.query("INSERT INTO public.veyron_admin_users VALUES ($1,'owner',true),($2,'admin',true),($3,'admin',false)",[owner,staff,outsider]);
 for(const [id,ref] of [[order,'GW-101'],[second,'GW-102'],[third,'GW-103']]){
  await db.query("INSERT INTO public.orders VALUES($1,$2,135,'pending','pending','pickup',now())",[id,ref]);
  await db.query("INSERT INTO public.order_items(order_id,sku,quantity,unit_price) VALUES($1,'GW-12345678',1,100)",[id]);
 }
 await db.exec(await readFile('supabase/candidates/payment-collection-transaction.sql','utf8'));
 const pay=async(id,ext,ref,amount=135,provider='BANK_CLEARED')=>(await db.query('select public.gw_record_verified_payment_candidate($1,$2,$3,$4,$5) result',[id,provider,ext,ref,amount])).rows[0].result;
 const reverse=async(id,ext)=>(await db.query("select public.gw_reverse_verified_payment_candidate($1,'BANK_CLEARED',$2) result",[id,ext])).rows[0].result;
 const release=async(id,actor=staff,digest=good,iss=issue,who=collector,age=0)=>(await db.query("select public.gw_release_collection_candidate($1,$2,$3,$4,$5,clock_timestamp()-($6::int * interval '1 minute'),decode($7,'hex')) result",[id,actor,who,appt,iss,age,digest])).rows[0].result;
 const authorise=async(id,iss=issue)=>{await db.query("UPDATE public.orders SET order_status='ready_for_collection' WHERE id=$1",[id]);await db.query("INSERT INTO gw_private.collection_authorizations(order_id,collector_id,appointment_id,issuance_id,pin_digest,approved_by,appointment_start,appointment_end,expires_at,hold,fraud_cleared) VALUES($1,$2,$3,$4,decode($5,'hex'),$6,now()-interval '10 min',now()+interval '1 hour',now()+interval '30 min',false,true)",[id,collector,appt,iss,good,owner]);};
 await db.exec('SET ROLE service_role');
 await assert.rejects(pay(order,'bank-1','GW-101',134),/PAYMENT_MISMATCH/);
 await assert.rejects(pay(order,'bank-1','wrong'),/PAYMENT_MISMATCH/);
 await assert.rejects(pay(order,'bank-1','GW-101',135,'UPLOADED_PROOF'),/PAYMENT_MISMATCH/);
 assert.equal((await pay(order,'bank-1','GW-101')).replay,false);
 assert.equal((await pay(order,'bank-1','GW-101')).replay,true);
 await assert.rejects(pay(second,'bank-1','GW-102'),/unique|duplicate/i);
 assert.equal((await pay(second,'bank-2','GW-102')).verified,true);
 await assert.rejects(release(order),/ORDER_NOT_READY/);
 await authorise(order);await authorise(second,u(7));
 await assert.rejects(release(order,outsider),/STAFF_NOT_AUTHORISED/);
 await assert.rejects(release(order,staff,good,u(99)),/PASS_SUPERSEDED/);
 await assert.rejects(release(order,staff,good,issue,u(99)),/COLLECTOR_MISMATCH/);
 await assert.rejects(release(order,staff,good,issue,collector,6),/STALE_IDENTITY/);
 await db.query("UPDATE gw_private.collection_authorizations SET hold=true WHERE order_id=$1",[order]);
 await assert.rejects(release(order),/PASS_NOT_ACTIVE/);
 await db.query("UPDATE gw_private.collection_authorizations SET hold=false WHERE order_id=$1",[order]);
 const attempts=await release(order,staff,bad);assert.equal(attempts.failed_attempts,1);
 const results=await Promise.allSettled([release(order),release(order)]);
 assert.equal(results.filter(x=>x.status==='fulfilled'&&x.value.released).length,1);
 assert.equal(results.filter(x=>x.status==='rejected').length,1);
 assert.equal((await reverse(order,'bank-1')).manual_review,true);
 assert.equal((await reverse(order,'bank-1')).replay,true);
 assert.equal((await reverse(second,'bank-2')).manual_review,false);
 await assert.rejects(release(second,staff,good,u(7)),/PAYMENT_OR_PICKUP/);
 await pay(third,'bank-3','GW-103');await authorise(third,u(8));
 for(let i=1;i<=5;i++){const x=await release(third,staff,bad,u(8));assert.equal(x.failed_attempts,i);assert.equal(x.locked,i===5)}
 await assert.rejects(release(third,staff,good,u(8)),/PASS_NOT_ACTIVE/);
 await db.exec('RESET ROLE');
 const events=(await db.query("SELECT event_type,item_snapshot FROM gw_private.collection_release_events")).rows;
 assert.equal(events.filter(x=>x.event_type==='COLLECTION_RELEASED').length,1);
 assert.equal(events.filter(x=>x.event_type==='COLLECTION_PIN_REJECTED').length,6);
 assert.equal(events.find(x=>x.event_type==='COLLECTION_RELEASED').item_snapshot[0].sku,'GW-12345678');
 for(const role of ['anon','authenticated']){
  await db.exec('SET ROLE '+role);
  await assert.rejects(pay(order,'bank-1','GW-101'),/permission denied/i);
  await assert.rejects(reverse(order,'bank-1'),/permission denied/i);
  await assert.rejects(release(order),/permission denied/i);
  await assert.rejects(db.query('SELECT * FROM gw_private.collection_authorizations'),/permission denied/i);
  await db.exec('RESET ROLE');
 }
 console.log('PAYMENT_COLLECTION_TRANSACTION_CANDIDATE_PASS');
} finally {await db.close();}
