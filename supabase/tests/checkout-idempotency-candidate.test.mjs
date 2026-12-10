import {PGlite} from '@electric-sql/pglite';import {readFile} from 'node:fs/promises';import assert from 'node:assert/strict';
const db=new PGlite();
try{
await db.exec(`CREATE ROLE anon;CREATE ROLE authenticated;CREATE ROLE service_role;CREATE SCHEMA auth;CREATE TABLE auth.users(id uuid PRIMARY KEY);INSERT INTO auth.users VALUES('00000000-0000-4000-8000-000000000001'),('00000000-0000-4000-8000-000000000002');CREATE TABLE public.orders(id uuid PRIMARY KEY DEFAULT gen_random_uuid());CREATE FUNCTION public.create_store_order_v3(p jsonb,v text,u uuid) RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER AS $$ DECLARE oid uuid;BEGIN IF p->>'fail'='true' THEN RAISE EXCEPTION 'SIMULATED_FAILURE';END IF;INSERT INTO public.orders DEFAULT VALUES RETURNING id INTO oid;RETURN jsonb_build_object('order_id',oid,'total',100);END $$;REVOKE ALL ON FUNCTION public.create_store_order_v3(jsonb,text,uuid) FROM PUBLIC;GRANT EXECUTE ON FUNCTION public.create_store_order_v3(jsonb,text,uuid) TO service_role;`);
await db.exec(await readFile('supabase/candidates/checkout-idempotency.sql','utf8'));
const a='00000000-0000-4000-8000-000000000001',b='00000000-0000-4000-8000-000000000002',key='00000000-0000-4000-8000-000000000099',other='00000000-0000-4000-8000-000000000098';
async function submit(p,user=a,id=key){return (await db.query('SELECT public.create_store_order_v4($1::jsonb,$2,$3::uuid,$4::uuid) AS result',[JSON.stringify(p),'policy',user,id])).rows[0].result}
await db.exec('SET ROLE service_role');
const first=await submit({qty:2});assert.equal(first.idempotent_replay,false);const repeat=await submit({qty:2});assert.equal(repeat.order_id,first.order_id);assert.equal(repeat.idempotent_replay,true);
await assert.rejects(submit({qty:3}),/IDEMPOTENCY_REQUEST_CHANGED/);
const distinct=await submit({qty:2},b);assert.notEqual(distinct.order_id,first.order_id);
await assert.rejects(submit({fail:true},a,other),/SIMULATED_FAILURE/);const recovered=await submit({qty:1},a,other);assert.equal(recovered.idempotent_replay,false);
await db.exec('RESET ROLE');assert.equal(Number((await db.query('SELECT count(*) n FROM public.orders')).rows[0].n),3);
for(const role of ['anon','authenticated']){await db.exec('SET ROLE '+role);await assert.rejects(submit({qty:2}),/permission denied/i);await assert.rejects(db.query('SELECT * FROM gw_private.checkout_idempotency'),/permission denied/i);await db.exec('RESET ROLE')}
console.log('CHECKOUT_IDEMPOTENCY_CANDIDATE_PASS');
}finally{await db.close()}
