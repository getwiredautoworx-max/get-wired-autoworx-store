-- REVIEW CANDIDATE ONLY: execute in isolated test DB, not production.
-- Wrap existing create_store_order_v3 atomically; customer ID is derived by authenticated edge handler.
CREATE SCHEMA IF NOT EXISTS gw_private;
CREATE TABLE gw_private.checkout_idempotency (
 customer_id uuid NOT NULL REFERENCES auth.users(id),
 request_id uuid NOT NULL,
 request_hash bytea NOT NULL,
 order_id uuid REFERENCES public.orders(id),
 result jsonb,
 created_at timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY(customer_id,request_id),
 CHECK ((order_id IS NULL)=(result IS NULL))
);
ALTER TABLE gw_private.checkout_idempotency ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON gw_private.checkout_idempotency FROM PUBLIC,anon,authenticated;
GRANT USAGE ON SCHEMA gw_private TO service_role;
GRANT SELECT,INSERT,UPDATE ON gw_private.checkout_idempotency TO service_role;
CREATE POLICY checkout_idempotency_service ON gw_private.checkout_idempotency TO service_role USING (true) WITH CHECK (true);
CREATE FUNCTION public.create_store_order_v4(p_order_payload jsonb,p_policy_version text,p_customer_user_id uuid,p_request_id uuid)
RETURNS jsonb LANGUAGE plpgsql SECURITY INVOKER SET search_path='' AS $$
DECLARE
  fingerprint bytea;
  saved gw_private.checkout_idempotency%ROWTYPE;
  created jsonb;
  oid uuid;
BEGIN
  IF p_customer_user_id IS NULL OR p_request_id IS NULL OR jsonb_typeof(p_order_payload) IS DISTINCT FROM 'object' THEN RAISE EXCEPTION 'INVALID_CHECKOUT_REQUEST'; END IF;
  fingerprint := pg_catalog.sha256(pg_catalog.convert_to(jsonb_build_array(p_policy_version,p_order_payload)::text,'UTF8'));
  INSERT INTO gw_private.checkout_idempotency(customer_id,request_id,request_hash) VALUES(p_customer_user_id,p_request_id,fingerprint) ON CONFLICT(customer_id,request_id) DO NOTHING;
  SELECT * INTO STRICT saved FROM gw_private.checkout_idempotency WHERE customer_id=p_customer_user_id AND request_id=p_request_id FOR UPDATE;
  IF saved.request_hash IS DISTINCT FROM fingerprint THEN RAISE EXCEPTION 'IDEMPOTENCY_REQUEST_CHANGED'; END IF;
  IF saved.result IS NOT NULL THEN RETURN saved.result || jsonb_build_object('idempotent_replay',true); END IF;
  created := public.create_store_order_v3(p_order_payload,p_policy_version,p_customer_user_id);
  oid := (created->>'order_id')::uuid;
  IF oid IS NULL THEN RAISE EXCEPTION 'ORDER_ID_MISSING'; END IF;
  UPDATE gw_private.checkout_idempotency SET order_id=oid,result=created WHERE customer_id=p_customer_user_id AND request_id=p_request_id;
  RETURN created || jsonb_build_object('idempotent_replay',false);
END $$;
REVOKE ALL ON FUNCTION public.create_store_order_v4(jsonb,text,uuid,uuid) FROM PUBLIC,anon,authenticated;
GRANT EXECUTE ON FUNCTION public.create_store_order_v4(jsonb,text,uuid,uuid) TO service_role;
