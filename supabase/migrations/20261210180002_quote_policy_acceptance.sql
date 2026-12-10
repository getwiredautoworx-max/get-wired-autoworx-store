-- Existing supplier quotation acceptance: one transaction, no payment-provider activation.
BEGIN;
ALTER TABLE gw_private.quote_customer_offers ADD COLUMN IF NOT EXISTS policy_acceptance jsonb,
 ADD COLUMN IF NOT EXISTS fulfilment_method text CHECK (fulfilment_method IN ('pickup','delivery')),
 ADD COLUMN IF NOT EXISTS fulfilment_address text;
CREATE OR REPLACE FUNCTION gw_private.guard_new_customer_offer()
RETURNS trigger LANGUAGE plpgsql SECURITY INVOKER SET search_path=pg_catalog AS $$
DECLARE state text;
BEGIN
 SELECT status INTO state FROM gw_private.quote_requests WHERE id=NEW.quote_request_id FOR UPDATE;
 IF NOT FOUND OR state NOT IN ('REQUESTED','SENT_TO_SUPPLIER','SUPPLIER_RESPONSE','OWNER_REVIEW','QUOTED_TO_CUSTOMER') OR EXISTS(SELECT 1 FROM gw_private.quote_customer_offers WHERE quote_request_id=NEW.quote_request_id AND accepted_at IS NOT NULL) THEN
  RAISE EXCEPTION 'Cannot replace an accepted or closed quotation';
 END IF;
 RETURN NEW;
END; $;
REVOKE ALL ON FUNCTION gw_private.guard_new_customer_offer() FROM PUBLIC,anon,authenticated;
DROP TRIGGER IF EXISTS guard_new_customer_offer ON gw_private.quote_customer_offers;
CREATE TRIGGER guard_new_customer_offer BEFORE INSERT ON gw_private.quote_customer_offers FOR EACH ROW EXECUTE FUNCTION gw_private.guard_new_customer_offer();
CREATE OR REPLACE FUNCTION public.accept_store_quote_v2(p_public_token text,p_offer_id uuid,p_expected_total numeric,p_policy_version text,p_terms_accepted boolean,p_returns_accepted boolean)
RETURNS jsonb LANGUAGE plpgsql SECURITY INVOKER SET search_path=pg_catalog AS $$
DECLARE
 q gw_private.quote_requests%ROWTYPE;
 o gw_private.quote_customer_offers%ROWTYPE;
 qid uuid;
 latest_id uuid;
 accepted_time timestamptz;
 receipt jsonb;
BEGIN
 IF p_public_token IS NULL OR p_public_token !~ '^[a-f0-9]{64}$' OR p_offer_id IS NULL OR p_expected_total IS NULL OR p_expected_total<=0 OR p_terms_accepted IS DISTINCT FROM true OR p_returns_accepted IS DISTINCT FROM true OR p_policy_version IS DISTINCT FROM 'GW-TERMS-RETURNS-2026-12-10-165770c3-4dbe5daf' THEN RAISE EXCEPTION 'Invalid acceptance'; END IF;
 SELECT quote_request_id INTO qid FROM gw_private.quote_customer_offers WHERE id=p_offer_id AND public_token=p_public_token;
 IF NOT FOUND THEN RAISE EXCEPTION 'Quotation unavailable'; END IF;
 SELECT * INTO q FROM gw_private.quote_requests WHERE id=qid FOR UPDATE;
 IF NOT FOUND THEN RAISE EXCEPTION 'Quotation unavailable'; END IF;
 SELECT * INTO o FROM gw_private.quote_customer_offers WHERE id=p_offer_id AND public_token=p_public_token FOR UPDATE;
 IF NOT FOUND THEN RAISE EXCEPTION 'Quotation unavailable'; END IF;
 SELECT id INTO latest_id FROM gw_private.quote_customer_offers WHERE quote_request_id=q.id ORDER BY created_at DESC,id DESC LIMIT 1;
 accepted_time:=clock_timestamp();
 IF o.fulfilment_method IS NULL OR o.fulfilment_method NOT IN ('pickup','delivery') OR (o.fulfilment_method='pickup' AND (o.packaging_total<>0 OR o.delivery_total<>0)) OR (o.fulfilment_method='delivery' AND (coalesce(trim(o.fulfilment_address),'')='' OR o.delivery_total<=0 OR o.packaging_total<>q.quantity*35)) THEN RAISE EXCEPTION 'Invalid fulfilment terms'; END IF;
 IF latest_id IS DISTINCT FROM o.id OR o.approved_at IS NULL OR o.expires_at IS NULL OR o.expires_at<=accepted_time OR o.currency IS DISTINCT FROM 'ZAR' OR o.grand_total IS DISTINCT FROM p_expected_total THEN RAISE EXCEPTION 'Quotation changed or expired'; END IF;
 IF o.accepted_at IS NOT NULL THEN
  IF q.status='ACCEPTED_PAYMENT_PENDING' AND o.policy_acceptance->>'policy_version'=p_policy_version AND o.policy_acceptance->'terms_accepted'='true'::jsonb AND o.policy_acceptance->'returns_accepted'='true'::jsonb THEN
   RETURN jsonb_build_object('id',o.id,'grand_total',o.grand_total,'currency',o.currency,'accepted_at',o.accepted_at);
  END IF;
  RAISE EXCEPTION 'Quotation already processed; contact us';
 END IF;
 IF q.status<>'QUOTED_TO_CUSTOMER' THEN RAISE EXCEPTION 'Quotation not open for acceptance'; END IF;
 receipt:=jsonb_build_object('policy_version',p_policy_version,'terms_accepted',true,'returns_accepted',true,'accepted_at',accepted_time,'offer_id',o.id,'quote_id',q.id,'quote_number',q.quote_number,'sku',q.public_sku,'product',q.product_name,'quantity',q.quantity,'unit_selling_price',o.unit_selling_price,'merchandise_total',o.merchandise_total,'packaging_total',o.packaging_total,'delivery_total',o.delivery_total,'grand_total',o.grand_total,'currency',o.currency,'expires_at',o.expires_at,'fulfilment_method',o.fulfilment_method,'fulfilment_address',o.fulfilment_address,'purchase_notice','Confirm part suitability. Professional installation is required where specified. Special-order restrictions, product-specific warranty conditions, lawful buying credit, return costs and restocking conditions apply. Statutory rights remain unaffected.' );
 UPDATE gw_private.quote_customer_offers SET accepted_at=accepted_time,policy_acceptance=receipt WHERE id=o.id;
 UPDATE gw_private.quote_requests SET status='ACCEPTED_PAYMENT_PENDING',updated_at=accepted_time WHERE id=q.id;
 INSERT INTO gw_private.quote_events(quote_request_id,event_type,details) VALUES(q.id,'CUSTOMER_ACCEPTED',receipt);
 RETURN jsonb_build_object('id',o.id,'grand_total',o.grand_total,'currency',o.currency,'accepted_at',accepted_time);
END; $;
REVOKE ALL ON FUNCTION public.accept_store_quote_v2(text,uuid,numeric,text,boolean,boolean) FROM PUBLIC,anon,authenticated;
GRANT EXECUTE ON FUNCTION public.accept_store_quote_v2(text,uuid,numeric,text,boolean,boolean) TO service_role;
-- Prevent a legacy status update or supplier-response race from reopening an accepted quote.
CREATE OR REPLACE FUNCTION gw_private.guard_accepted_quote()
RETURNS trigger LANGUAGE plpgsql SECURITY INVOKER SET search_path=pg_catalog AS $
BEGIN
 IF EXISTS(SELECT 1 FROM gw_private.quote_customer_offers WHERE quote_request_id=OLD.id AND accepted_at IS NOT NULL) THEN
  IF NEW.status IN ('REQUESTED','SENT_TO_SUPPLIER','SUPPLIER_RESPONSE','OWNER_REVIEW','QUOTED_TO_CUSTOMER')
     OR NEW.product_id IS DISTINCT FROM OLD.product_id OR NEW.public_sku IS DISTINCT FROM OLD.public_sku
     OR NEW.product_name IS DISTINCT FROM OLD.product_name OR NEW.quantity IS DISTINCT FROM OLD.quantity
     OR NEW.supplier_id IS DISTINCT FROM OLD.supplier_id
  THEN RAISE EXCEPTION 'Accepted quote is locked'; END IF;
 END IF;
 RETURN NEW;
END; $;
REVOKE ALL ON FUNCTION gw_private.guard_accepted_quote() FROM PUBLIC,anon,authenticated;
DROP TRIGGER IF EXISTS guard_accepted_quote ON gw_private.quote_requests;
CREATE TRIGGER guard_accepted_quote BEFORE UPDATE ON gw_private.quote_requests FOR EACH ROW EXECUTE FUNCTION gw_private.guard_accepted_quote();
COMMIT;
