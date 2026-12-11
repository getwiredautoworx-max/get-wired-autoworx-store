-- Review-only launch safeguard. Install AFTER payment-collection-transaction.sql.
-- Revoke the legacy staff mutation entry point: its old implementation could mark paid
-- or release stock without a bank/provider receipt or a known inventory reservation.
-- Production rollout must wire the replacement staff operations first.
REVOKE EXECUTE ON FUNCTION public.admin_update_order(uuid,text,text,text,text,text) FROM PUBLIC,anon,authenticated,service_role;

CREATE FUNCTION gw_private.guard_trading_order_state() RETURNS trigger
LANGUAGE plpgsql SECURITY INVOKER SET search_path='' AS $$
DECLARE receipt gw_private.verified_order_payment%ROWTYPE; has_receipt boolean; state_changed boolean;
BEGIN
 IF TG_OP='INSERT' THEN
  IF NEW.payment_status IS DISTINCT FROM 'pending' OR NEW.order_status IS DISTINCT FROM 'pending' THEN RAISE EXCEPTION 'NEW_ORDER_MUST_BE_PENDING'; END IF;
  RETURN NEW;
 END IF;
 state_changed:=NEW.order_status IS DISTINCT FROM OLD.order_status;
 SELECT * INTO receipt FROM gw_private.verified_order_payment WHERE order_id=OLD.id;
 has_receipt:=FOUND;
 -- The receipt is authoritative. Freeze all commercial identity and amounts once
 -- evidence exists, including after reversal; corrections require separate review.
 IF has_receipt AND (NEW.payment_reference IS DISTINCT FROM OLD.payment_reference OR NEW.total IS DISTINCT FROM OLD.total OR
   NEW.subtotal IS DISTINCT FROM OLD.subtotal OR NEW.packaging_fee IS DISTINCT FROM OLD.packaging_fee OR
   NEW.delivery_fee IS DISTINCT FROM OLD.delivery_fee OR NEW.customer_id IS DISTINCT FROM OLD.customer_id OR
   NEW.policy_acknowledged_by IS DISTINCT FROM OLD.policy_acknowledged_by OR NEW.delivery_method IS DISTINCT FROM OLD.delivery_method)
 THEN RAISE EXCEPTION 'VERIFIED_ORDER_IMMUTABLE'; END IF;
 IF NEW.payment_status IS DISTINCT FROM OLD.payment_status THEN
  IF NEW.payment_status='paid' AND (NOT has_receipt OR receipt.status IS DISTINCT FROM 'VERIFIED' OR receipt.amount IS DISTINCT FROM NEW.total OR receipt.order_reference IS DISTINCT FROM NEW.payment_reference)
  THEN RAISE EXCEPTION 'VERIFIED_PAYMENT_REQUIRED'; END IF;
  IF has_receipt AND receipt.status='VERIFIED' AND NEW.payment_status IS DISTINCT FROM 'paid' THEN RAISE EXCEPTION 'VERIFIED_REVERSAL_REQUIRED'; END IF;
  IF NEW.payment_status='reversed' AND (NOT has_receipt OR receipt.status IS DISTINCT FROM 'REVERSED') THEN RAISE EXCEPTION 'VERIFIED_REVERSAL_REQUIRED'; END IF;
 END IF;
 IF state_changed AND NEW.order_status IN ('confirmed','processing','ready_for_pickup','ready_for_collection','shipped','collected','completed') THEN
  IF NEW.payment_status IS DISTINCT FROM 'paid' OR NOT has_receipt OR receipt.status IS DISTINCT FROM 'VERIFIED' OR receipt.amount IS DISTINCT FROM NEW.total OR receipt.order_reference IS DISTINCT FROM NEW.payment_reference THEN RAISE EXCEPTION 'VERIFIED_PAYMENT_REQUIRED'; END IF;
  IF NEW.order_status='ready_for_pickup' THEN RAISE EXCEPTION 'SECURE_COLLECTION_WORKFLOW_REQUIRED'; END IF;
  IF NEW.order_status IN ('ready_for_collection','collected') AND NEW.delivery_method IS DISTINCT FROM 'pickup' THEN RAISE EXCEPTION 'PICKUP_REQUIRED'; END IF;
  IF NEW.order_status='collected' AND NOT EXISTS(SELECT 1 FROM gw_private.collection_authorizations c WHERE c.order_id=OLD.id AND c.status='CONSUMED' AND c.consumed_at IS NOT NULL AND NOT c.hold AND c.fraud_cleared) THEN RAISE EXCEPTION 'SECURE_COLLECTION_WORKFLOW_REQUIRED'; END IF;
  IF NEW.order_status='completed' AND NEW.delivery_method='pickup' AND (OLD.order_status IS DISTINCT FROM 'collected' OR NOT EXISTS(SELECT 1 FROM gw_private.collection_release_events e WHERE e.order_id=OLD.id AND e.event_type='COLLECTION_RELEASED')) THEN RAISE EXCEPTION 'SECURE_COLLECTION_WORKFLOW_REQUIRED'; END IF;
  -- No trusted carrier evidence adapter has been approved yet.
  IF NEW.order_status='shipped' OR (NEW.order_status='completed' AND NEW.delivery_method IS DISTINCT FROM 'pickup') THEN RAISE EXCEPTION 'VERIFIED_DISPATCH_WORKFLOW_REQUIRED'; END IF;
 END IF;
 RETURN NEW;
END $$;
REVOKE ALL ON FUNCTION gw_private.guard_trading_order_state() FROM PUBLIC,anon,authenticated;
GRANT EXECUTE ON FUNCTION gw_private.guard_trading_order_state() TO service_role;
CREATE TRIGGER gw_guard_trading_order_state BEFORE INSERT OR UPDATE ON public.orders
FOR EACH ROW EXECUTE FUNCTION gw_private.guard_trading_order_state();

-- Staff can save administrative notes without mutating payment, stock, or fulfilment.
-- The server derives staff ID from the verified session; no browser calls this RPC directly.
CREATE FUNCTION public.gw_update_order_notes_candidate(p_staff uuid,p_order uuid,p_notes text,p_customer_reference text)
RETURNS jsonb LANGUAGE plpgsql SECURITY INVOKER SET search_path='' AS $$
DECLARE o public.orders%ROWTYPE;
BEGIN
 IF NOT EXISTS(SELECT 1 FROM public.veyron_admin_users WHERE user_id=p_staff AND enabled IS TRUE AND role IN ('owner','admin')) THEN RAISE EXCEPTION 'OWNER_REQUIRED'; END IF;
 IF length(coalesce(p_notes,''))>5000 OR length(coalesce(p_customer_reference,''))>200 THEN RAISE EXCEPTION 'INVALID_NOTES'; END IF;
 UPDATE public.orders SET notes=CASE WHEN p_notes IS NULL THEN notes ELSE nullif(trim(p_notes),'') END,
 customer_reference=CASE WHEN p_customer_reference IS NULL THEN customer_reference ELSE nullif(trim(p_customer_reference),'') END,
 updated_at=clock_timestamp() WHERE id=p_order RETURNING * INTO STRICT o;
 RETURN jsonb_build_object('order_id',o.id,'order_number',o.order_number,'updated_at',o.updated_at);
END $$;
REVOKE ALL ON FUNCTION public.gw_update_order_notes_candidate(uuid,uuid,text,text) FROM PUBLIC,anon,authenticated;
GRANT EXECUTE ON FUNCTION public.gw_update_order_notes_candidate(uuid,uuid,text,text) TO service_role;
