-- REVIEW CANDIDATE ONLY. Do not apply to production.
-- The trusted payment adapter must independently verify bank clearance/provider events.
-- The authenticated staff adapter must derive actor ID from a verified session, never browser fields.
-- All changes to order totals, payment, holds, collector, appointment and release must lock the order first.
CREATE SCHEMA IF NOT EXISTS gw_private;
CREATE TABLE gw_private.verified_order_payment (
 order_id uuid PRIMARY KEY REFERENCES public.orders(id),
 provider text NOT NULL CHECK (provider IN ('BANK_CLEARED','PROVIDER_VERIFIED')),
 external_reference text NOT NULL CHECK (length(external_reference) BETWEEN 1 AND 200),
 order_reference text NOT NULL CHECK (length(order_reference) BETWEEN 1 AND 200),
 amount numeric NOT NULL CHECK (amount>0 AND amount=round(amount,2)),
 status text NOT NULL CHECK (status IN ('VERIFIED','REVERSED')),
 verified_at timestamptz NOT NULL DEFAULT clock_timestamp(),
 reversed_at timestamptz,
 UNIQUE(provider,external_reference),
 CHECK ((status='REVERSED')=(reversed_at IS NOT NULL))
);
CREATE TABLE gw_private.collection_authorizations (
 order_id uuid PRIMARY KEY REFERENCES public.orders(id),
 collector_id uuid NOT NULL,
 appointment_id uuid NOT NULL,
 issuance_id uuid NOT NULL UNIQUE,
 pin_digest bytea NOT NULL CHECK (octet_length(pin_digest)=32),
 approved_by uuid NOT NULL,
 appointment_start timestamptz NOT NULL,
 appointment_end timestamptz NOT NULL,
 expires_at timestamptz NOT NULL,
 hold boolean NOT NULL DEFAULT true,
 fraud_cleared boolean NOT NULL DEFAULT false,
 failed_attempts integer NOT NULL DEFAULT 0 CHECK (failed_attempts BETWEEN 0 AND 5),
 status text NOT NULL DEFAULT 'ISSUED' CHECK(status IN ('ISSUED','LOCKED','CONSUMED','REVOKED')),
 consumed_at timestamptz,
 CHECK (appointment_start<appointment_end AND expires_at<=appointment_end AND expires_at>appointment_start),
 CHECK ((status='CONSUMED')=(consumed_at IS NOT NULL)),
 CHECK ((status='LOCKED' AND failed_attempts=5) OR (status<>'LOCKED' AND failed_attempts<5))
);
CREATE TABLE gw_private.collection_release_events (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
 order_id uuid NOT NULL REFERENCES public.orders(id),
 issuance_id uuid NOT NULL,
 actor_id uuid NOT NULL,
 event_type text NOT NULL CHECK(event_type IN ('COLLECTION_PIN_REJECTED','COLLECTION_RELEASED')),
 created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
 item_snapshot jsonb,
 CHECK ((event_type='COLLECTION_RELEASED')=(item_snapshot IS NOT NULL))
);
CREATE UNIQUE INDEX collection_release_once ON gw_private.collection_release_events(order_id) WHERE event_type='COLLECTION_RELEASED';
ALTER TABLE gw_private.verified_order_payment ENABLE ROW LEVEL SECURITY;
ALTER TABLE gw_private.collection_authorizations ENABLE ROW LEVEL SECURITY;
ALTER TABLE gw_private.collection_release_events ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON gw_private.verified_order_payment,gw_private.collection_authorizations,gw_private.collection_release_events FROM PUBLIC,anon,authenticated;
GRANT USAGE ON SCHEMA gw_private TO service_role;
GRANT SELECT,INSERT,UPDATE ON gw_private.verified_order_payment,gw_private.collection_authorizations TO service_role;
GRANT SELECT,INSERT ON gw_private.collection_release_events TO service_role;
CREATE POLICY verified_payment_service ON gw_private.verified_order_payment TO service_role USING (true) WITH CHECK (true);
CREATE POLICY collection_authorization_service ON gw_private.collection_authorizations TO service_role USING (true) WITH CHECK (true);
CREATE POLICY collection_event_service ON gw_private.collection_release_events TO service_role USING (true) WITH CHECK (true);

-- Idempotent reconciliation of a single full cleared payment; no partial/overpaid/refunded order auto-release.
-- p_provider and p_external_reference are supplied only by the independently verified server adapter.
CREATE FUNCTION public.gw_record_verified_payment_candidate(p_order_id uuid,p_provider text,p_external_reference text,p_order_reference text,p_amount numeric)
RETURNS jsonb LANGUAGE plpgsql SECURITY INVOKER SET search_path='' AS $$
DECLARE o public.orders%ROWTYPE; old gw_private.verified_order_payment%ROWTYPE;
BEGIN
 SELECT * INTO STRICT o FROM public.orders WHERE id=p_order_id FOR UPDATE;
 IF p_provider IS NULL OR p_provider NOT IN ('BANK_CLEARED','PROVIDER_VERIFIED') OR p_external_reference IS NULL OR length(p_external_reference) NOT BETWEEN 1 AND 200
 OR p_order_reference IS NULL OR p_order_reference IS DISTINCT FROM o.payment_reference OR p_amount IS NULL OR p_amount<=0
 OR p_amount<>round(p_amount,2) OR p_amount IS DISTINCT FROM o.total THEN RAISE EXCEPTION 'PAYMENT_MISMATCH'; END IF;
 SELECT * INTO old FROM gw_private.verified_order_payment WHERE order_id=p_order_id FOR UPDATE;
 IF FOUND THEN
  IF old.provider IS DISTINCT FROM p_provider OR old.external_reference IS DISTINCT FROM p_external_reference OR old.order_reference IS DISTINCT FROM p_order_reference OR old.amount IS DISTINCT FROM p_amount OR old.status<>'VERIFIED' OR o.payment_status IS DISTINCT FROM 'paid' THEN RAISE EXCEPTION 'PAYMENT_CONFLICT'; END IF;
  RETURN jsonb_build_object('verified',true,'replay',true);
 END IF;
 IF o.payment_status IS DISTINCT FROM 'pending' OR o.order_status IS DISTINCT FROM 'pending' THEN RAISE EXCEPTION 'ORDER_NOT_PENDING'; END IF;
 INSERT INTO gw_private.verified_order_payment(order_id,provider,external_reference,order_reference,amount,status)
 VALUES(p_order_id,p_provider,p_external_reference,p_order_reference,p_amount,'VERIFIED');
 UPDATE public.orders SET payment_status='paid',updated_at=clock_timestamp() WHERE id=p_order_id;
 RETURN jsonb_build_object('verified',true,'replay',false);
END $$;
REVOKE ALL ON FUNCTION public.gw_record_verified_payment_candidate(uuid,text,text,text,numeric) FROM PUBLIC,anon,authenticated;
GRANT EXECUTE ON FUNCTION public.gw_record_verified_payment_candidate(uuid,text,text,text,numeric) TO service_role;

-- Reversal blocks future collection in the same transaction; already collected orders need manual investigation.
CREATE FUNCTION public.gw_reverse_verified_payment_candidate(p_order_id uuid,p_provider text,p_external_reference text)
RETURNS jsonb LANGUAGE plpgsql SECURITY INVOKER SET search_path='' AS $$
DECLARE o public.orders%ROWTYPE; receipt gw_private.verified_order_payment%ROWTYPE;
BEGIN
 SELECT * INTO STRICT o FROM public.orders WHERE id=p_order_id FOR UPDATE;
 SELECT * INTO STRICT receipt FROM gw_private.verified_order_payment WHERE order_id=p_order_id FOR UPDATE;
 IF receipt.provider IS DISTINCT FROM p_provider OR receipt.external_reference IS DISTINCT FROM p_external_reference THEN RAISE EXCEPTION 'PAYMENT_MISMATCH'; END IF;
 IF receipt.status='REVERSED' THEN RETURN jsonb_build_object('reversed',true,'replay',true); END IF;
 UPDATE gw_private.verified_order_payment SET status='REVERSED',reversed_at=clock_timestamp() WHERE order_id=p_order_id;
 UPDATE public.orders SET payment_status='reversed',updated_at=clock_timestamp() WHERE id=p_order_id;
 UPDATE gw_private.collection_authorizations SET hold=true WHERE order_id=p_order_id;
 RETURN jsonb_build_object('reversed',true,'replay',false,'manual_review',EXISTS(SELECT 1 FROM gw_private.collection_release_events WHERE order_id=p_order_id AND event_type='COLLECTION_RELEASED'));
END $$;
REVOKE ALL ON FUNCTION public.gw_reverse_verified_payment_candidate(uuid,text,text) FROM PUBLIC,anon,authenticated;
GRANT EXECUTE ON FUNCTION public.gw_reverse_verified_payment_candidate(uuid,text,text) TO service_role;

-- Candidate uses the existing orders row as authoritative state and the same keyed digest as secure-collection.mjs.
-- The trusted server derives p_actor_id, p_identity_verified_at, p_collector_id and the candidate HMAC digest.
-- No PIN or identity document is stored/logged. Failed PIN attempts return normally so they commit.
CREATE FUNCTION public.gw_release_collection_candidate(p_order_id uuid,p_actor_id uuid,p_collector_id uuid,p_appointment_id uuid,p_issuance_id uuid,p_identity_verified_at timestamptz,p_candidate_digest bytea)
RETURNS jsonb LANGUAGE plpgsql SECURITY INVOKER SET search_path='' AS $$
DECLARE o public.orders%ROWTYPE; receipt gw_private.verified_order_payment%ROWTYPE; pass gw_private.collection_authorizations%ROWTYPE; at_time timestamptz; items jsonb; attempts integer;
BEGIN
 SELECT * INTO STRICT o FROM public.orders WHERE id=p_order_id FOR UPDATE;
 IF NOT EXISTS(SELECT 1 FROM public.veyron_admin_users WHERE user_id=p_actor_id AND enabled IS TRUE AND role IN ('owner','admin') FOR SHARE) THEN RAISE EXCEPTION 'STAFF_NOT_AUTHORISED'; END IF;
 IF o.delivery_method IS DISTINCT FROM 'pickup' OR o.payment_status IS DISTINCT FROM 'paid' THEN RAISE EXCEPTION 'PAYMENT_OR_PICKUP_NOT_VERIFIED'; END IF;
 -- Explicit new ready state must be reached by a future authorised owner workflow.
 IF o.order_status IS DISTINCT FROM 'ready_for_collection' THEN RAISE EXCEPTION 'ORDER_NOT_READY'; END IF;
 SELECT * INTO STRICT receipt FROM gw_private.verified_order_payment WHERE order_id=p_order_id FOR UPDATE;
 IF receipt.status<>'VERIFIED' OR receipt.amount IS DISTINCT FROM o.total OR receipt.order_reference IS DISTINCT FROM o.payment_reference THEN RAISE EXCEPTION 'PAYMENT_MISMATCH'; END IF;
 SELECT * INTO STRICT pass FROM gw_private.collection_authorizations WHERE order_id=p_order_id FOR UPDATE;
 IF pass.hold OR NOT pass.fraud_cleared OR pass.status<>'ISSUED' OR pass.failed_attempts>=5 OR pass.consumed_at IS NOT NULL THEN RAISE EXCEPTION 'PASS_NOT_ACTIVE'; END IF;
 IF NOT EXISTS(SELECT 1 FROM public.veyron_admin_users WHERE user_id=pass.approved_by AND enabled IS TRUE AND role='owner' FOR SHARE) THEN RAISE EXCEPTION 'OWNER_APPROVAL_REQUIRED'; END IF;
 IF pass.collector_id IS DISTINCT FROM p_collector_id OR pass.appointment_id IS DISTINCT FROM p_appointment_id OR pass.issuance_id IS DISTINCT FROM p_issuance_id THEN RAISE EXCEPTION 'PASS_SUPERSEDED_OR_COLLECTOR_MISMATCH'; END IF;
 at_time:=clock_timestamp();
 IF at_time<pass.appointment_start OR at_time>=pass.appointment_end OR at_time>=pass.expires_at THEN RAISE EXCEPTION 'OUTSIDE_COLLECTION_WINDOW'; END IF;
 IF p_identity_verified_at IS NULL OR p_identity_verified_at<pass.appointment_start OR p_identity_verified_at>at_time OR at_time-p_identity_verified_at>interval '5 minutes' THEN RAISE EXCEPTION 'STALE_IDENTITY_VERIFICATION'; END IF;
 IF p_candidate_digest IS DISTINCT FROM pass.pin_digest THEN
  attempts:=pass.failed_attempts+1;
  UPDATE gw_private.collection_authorizations SET failed_attempts=attempts,status=CASE WHEN attempts=5 THEN 'LOCKED' ELSE 'ISSUED' END WHERE order_id=p_order_id;
  INSERT INTO gw_private.collection_release_events(order_id,issuance_id,actor_id,event_type) VALUES(p_order_id,p_issuance_id,p_actor_id,'COLLECTION_PIN_REJECTED');
  RETURN jsonb_build_object('released',false,'failed_attempts',attempts,'locked',attempts=5);
 END IF;
 SELECT jsonb_agg(jsonb_build_object('id',id,'sku',sku,'quantity',quantity,'unit_price',unit_price) ORDER BY id) INTO items FROM public.order_items WHERE order_id=p_order_id;
 IF items IS NULL THEN RAISE EXCEPTION 'ORDER_ITEMS_MISSING'; END IF;
 UPDATE gw_private.collection_authorizations SET status='CONSUMED',consumed_at=at_time WHERE order_id=p_order_id;
 UPDATE public.orders SET order_status='collected',updated_at=at_time WHERE id=p_order_id;
 INSERT INTO gw_private.collection_release_events(order_id,issuance_id,actor_id,event_type,item_snapshot) VALUES(p_order_id,p_issuance_id,p_actor_id,'COLLECTION_RELEASED',items);
 RETURN jsonb_build_object('released',true,'collected_at',at_time);
END $$;
REVOKE ALL ON FUNCTION public.gw_release_collection_candidate(uuid,uuid,uuid,uuid,uuid,timestamptz,bytea) FROM PUBLIC,anon,authenticated;
GRANT EXECUTE ON FUNCTION public.gw_release_collection_candidate(uuid,uuid,uuid,uuid,uuid,timestamptz,bytea) TO service_role;
