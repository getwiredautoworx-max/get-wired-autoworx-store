-- Incremental extension of deployed quote-only migration. Do not recreate existing tables.
-- Existing positive prices for unavailable legacy lines remain valid; new unavailable lines are NULL.
ALTER TABLE gw_private.basket_quote_lines ALTER COLUMN unit_price DROP NOT NULL;
ALTER TABLE gw_private.basket_quote_lines DROP CONSTRAINT basket_quote_lines_unit_price_check;
ALTER TABLE gw_private.basket_quote_lines ADD CONSTRAINT basket_quote_lines_unit_price_check CHECK (
 (confirmed_quantity=0 AND unit_price IS NULL)
 OR (unit_price IS NOT NULL AND unit_price>0 AND unit_price<=1000000 AND unit_price=round(unit_price,2))
);
CREATE OR REPLACE FUNCTION public.gw_issue_basket_quote_candidate(
 p_request uuid,p_staff uuid,p_expected_revision integer,p_confirmations jsonb,p_valid_until timestamptz
) RETURNS jsonb LANGUAGE plpgsql SECURITY INVOKER SET search_path='' AS $$
DECLARE req gw_private.basket_quote_requests%ROWTYPE; q gw_private.basket_quotes%ROWTYPE; l gw_private.basket_quote_request_lines%ROWTYPE;
 x jsonb; n int; rev int; now_at timestamptz:=clock_timestamp(); qty int; price numeric; until_at timestamptz;
BEGIN
 IF NOT EXISTS(SELECT 1 FROM public.veyron_admin_users WHERE user_id=p_staff AND enabled IS TRUE AND role IN ('owner','admin')) THEN RAISE EXCEPTION 'OWNER_REQUIRED'; END IF;
 IF p_expected_revision IS NULL OR p_expected_revision<0 OR p_valid_until IS NULL OR p_valid_until<=now_at OR p_valid_until>now_at+interval '7 days' THEN RAISE EXCEPTION 'INVALID_VALIDITY'; END IF;
 IF jsonb_typeof(p_confirmations) IS DISTINCT FROM 'array' OR jsonb_array_length(p_confirmations) NOT BETWEEN 1 AND 100 THEN RAISE EXCEPTION 'INVALID_CONFIRMATIONS'; END IF;
 -- Requests are immutable, so serialize issue/revision by a transaction-scoped advisory lock.
 -- This avoids granting UPDATE on the original customer request solely for a row lock.
 IF p_request IS NULL THEN RAISE EXCEPTION 'INVALID_REQUEST'; END IF;
 PERFORM pg_advisory_xact_lock(hashtextextended(p_request::text,71021));
 SELECT * INTO STRICT req FROM gw_private.basket_quote_requests WHERE id=p_request;
 SELECT * INTO q FROM gw_private.basket_quotes WHERE id=req.id FOR UPDATE;
 IF FOUND THEN
  IF q.status<>'SENT' THEN RAISE EXCEPTION 'QUOTE_LOCKED'; END IF;
  IF q.revision<>p_expected_revision THEN RAISE EXCEPTION 'SUPERSEDED_QUOTE'; END IF;
  rev:=q.revision+1;
  UPDATE gw_private.basket_quotes SET revision=rev,issued_at=now_at,expires_at=p_valid_until WHERE id=q.id;
 ELSE
  IF p_expected_revision<>0 THEN RAISE EXCEPTION 'SUPERSEDED_QUOTE'; END IF;
  rev:=1;
  INSERT INTO gw_private.basket_quotes(id,customer_id,revision,status,issued_at,expires_at,customer_name,customer_email,customer_phone)
  VALUES(req.id,req.customer_id,rev,'SENT',now_at,p_valid_until,req.customer_name,req.customer_email,req.customer_phone);
 END IF;
 SELECT count(*) INTO n FROM gw_private.basket_quote_request_lines WHERE request_id=req.id;
 IF n<>jsonb_array_length(p_confirmations) THEN RAISE EXCEPTION 'ALL_LINES_REQUIRE_CONFIRMATION'; END IF;
 IF (SELECT count(DISTINCT e->>'line_id') FROM jsonb_array_elements(p_confirmations) e)<>n THEN RAISE EXCEPTION 'DUPLICATE_CONFIRMATION'; END IF;
 FOR x IN SELECT * FROM jsonb_array_elements(p_confirmations) LOOP
  IF coalesce(x->>'line_id','') !~ '^[0-9a-fA-F-]{36}$' OR coalesce(x->>'confirmed_quantity','') !~ '^(0|[1-9][0-9]?)$' THEN RAISE EXCEPTION 'INVALID_CONFIRMATION'; END IF;
  SELECT * INTO STRICT l FROM gw_private.basket_quote_request_lines WHERE request_id=req.id AND line_id=(x->>'line_id')::uuid;
  qty:=(x->>'confirmed_quantity')::int;
  IF qty>l.quantity THEN RAISE EXCEPTION 'QUANTITY_EXCEEDS_REQUEST'; END IF;
  -- Zero confirmed quantity cannot be purchased, even if a reviewed indicative price exists.
  price:=(x->>'unit_price')::numeric;until_at:=(x->>'valid_until')::timestamptz;
  IF until_at IS NULL OR until_at<=now_at OR until_at>p_valid_until THEN RAISE EXCEPTION 'INVALID_REVIEWED_PRICE_OR_VALIDITY'; END IF;
  IF qty=0 THEN
   -- An unavailable product need not have a supplier price. Ignore legacy positive
   -- prices on unavailable lines; no amount can be selected for such a line.
   IF price IS NOT NULL AND (price<=0 OR price>1000000 OR price<>round(price,2)) THEN RAISE EXCEPTION 'INVALID_REVIEWED_PRICE_OR_VALIDITY'; END IF;
   price:=NULL;
  ELSIF price IS NULL OR price<=0 OR price>1000000 OR price<>round(price,2) THEN
   RAISE EXCEPTION 'INVALID_REVIEWED_PRICE_OR_VALIDITY';
  END IF;
  INSERT INTO gw_private.basket_quote_lines(quote_id,revision,line_id,product_id,sku,product_name,requested_quantity,confirmed_quantity,unit_price,valid_until)
  VALUES(req.id,rev,l.line_id,l.product_id,l.sku,l.product_name,l.quantity,qty,price,until_at);
 END LOOP;
 INSERT INTO gw_private.basket_quote_issues(quote_id,revision,issued_by) VALUES(req.id,rev,p_staff);
 RETURN jsonb_build_object('quote_id',req.id,'revision',rev,'expires_at',p_valid_until);
END $$;
REVOKE ALL ON FUNCTION public.gw_issue_basket_quote_candidate(uuid,uuid,integer,jsonb,timestamptz) FROM PUBLIC,anon,authenticated;
GRANT EXECUTE ON FUNCTION public.gw_issue_basket_quote_candidate(uuid,uuid,integer,jsonb,timestamptz) TO service_role;
