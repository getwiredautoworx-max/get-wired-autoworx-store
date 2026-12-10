-- Isolated candidate; not a migration. Requires integration review and tests.
-- Integer cents, ZAR only. No lending or deferred procurement.
begin;
create schema if not exists gwa_trade_candidate;
revoke all on schema gwa_trade_candidate from public, anon, authenticated;
create table gwa_trade_candidate.accounts (
 customer_id uuid primary key,
 status text not null default 'pending' check(status in ('pending','approved','suspended')),
 approved_at timestamptz,
 check(status <> 'approved' or approved_at is not null)
);
create table gwa_trade_candidate.credit_events (
 event_id uuid primary key,
 customer_id uuid not null,
 source_ref text not null check(length(trim(source_ref)) > 0),
 kind text not null check(kind in ('issue','redeem','restore')),
 amount_cents bigint not null check(amount_cents > 0 and amount_cents <= 100000000000),
 created_at timestamptz not null default now(),
 unique(kind,source_ref)
);
create index on gwa_trade_candidate.credit_events(customer_id);
alter table gwa_trade_candidate.accounts enable row level security;
alter table gwa_trade_candidate.credit_events enable row level security;
revoke all on all tables in schema gwa_trade_candidate from public, anon, authenticated;
-- Only trusted server after owner approval / verified order transition.
-- Integration must validate source_ref against real return/order and authenticate owner.
create function gwa_trade_candidate.post_credit(p_event uuid,p_customer uuid,p_source text,p_kind text,p_cents bigint)
returns bigint language plpgsql security invoker set search_path=pg_catalog,gwa_trade_candidate as $$
declare existing gwa_trade_candidate.credit_events%rowtype; balance bigint;
begin
 if p_event is null or p_customer is null or p_source is null or length(trim(p_source))=0 or p_kind is null or p_kind not in ('issue','redeem','restore') or p_cents is null or p_cents<=0 or p_cents>100000000000 then raise exception 'invalid credit event'; end if;
 perform pg_advisory_xact_lock(hashtextextended(p_customer::text,0));
 select * into existing from gwa_trade_candidate.credit_events where event_id=p_event or (kind=p_kind and source_ref=p_source);
 if found then
   if existing.event_id<>p_event or existing.customer_id<>p_customer or existing.source_ref<>p_source or existing.kind<>p_kind or existing.amount_cents<>p_cents then raise exception 'conflicting credit event'; end if;
 else
   select coalesce(sum(case when kind='redeem' then -amount_cents else amount_cents end),0) into balance from gwa_trade_candidate.credit_events where customer_id=p_customer;
   if p_kind='redeem' and balance<p_cents then raise exception 'insufficient buying credit'; end if;
   -- Restoration must match one prior redemption exactly, using same order source.
   if p_kind='restore' and not exists(select 1 from gwa_trade_candidate.credit_events where kind='redeem' and source_ref=p_source and customer_id=p_customer and amount_cents=p_cents) then raise exception 'no matching redemption'; end if;
   insert into gwa_trade_candidate.credit_events(event_id,customer_id,source_ref,kind,amount_cents) values(p_event,p_customer,p_source,p_kind,p_cents);
 end if;
 select coalesce(sum(case when kind='redeem' then -amount_cents else amount_cents end),0) into balance from gwa_trade_candidate.credit_events where customer_id=p_customer;
 return balance;
end $$;
revoke all on function gwa_trade_candidate.post_credit(uuid,uuid,text,text,bigint) from public,anon,authenticated;
-- No grants to application roles until trusted server integration and authorization tests.
commit;
