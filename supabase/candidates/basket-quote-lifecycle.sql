-- REVIEW CANDIDATE ONLY. Apply in isolated database after basket-quote-order.sql
-- and the existing two-policy acknowledgement migration. No live activation.
-- All caller identities must be derived from authenticated server sessions.
CREATE TABLE gw_private.basket_quote_requests (
 id uuid PRIMARY KEY, customer_id uuid NOT NULL REFERENCES auth.users(id),
 request_key uuid NOT NULL, customer_name text NOT NULL, customer_email text NOT NULL,
 customer_phone text NOT NULL, requested_items jsonb NOT NULL,
 created_at timestamptz NOT NULL DEFAULT now(), UNIQUE(customer_id,request_key)
);
CREATE TABLE gw_private.basket_quote_request_lines (
 request_id uuid NOT NULL REFERENCES gw_private.basket_quote_requests(id),
 line_id uuid NOT NULL DEFAULT gen_random_uuid(),
 product_id uuid NOT NULL REFERENCES public.products(id), sku text NOT NULL CHECK(sku ~ '^GW-[A-Z0-9]{8}$'),
 product_name text NOT NULL, quantity integer NOT NULL CHECK(quantity BETWEEN 1 AND 99),
 PRIMARY KEY(request_id,line_id),UNIQUE(request_id,sku)
);
CREATE TABLE gw_private.basket_quote_issues (
 quote_id uuid NOT NULL REFERENCES gw_private.basket_quotes(id),revision int NOT NULL,
 issued_by uuid NOT NULL,issued_at timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY(quote_id,revision)
);
ALTER TABLE gw_private.basket_quote_requests ENABLE ROW LEVEL SECURITY;
ALTER TABLE gw_private.basket_quote_request_lines ENABLE ROW LEVEL SECURITY;
ALTER TABLE gw_private.basket_quote_issues ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON gw_private.basket_quote_requests,gw_private.basket_quote_request_lines,gw_private.basket_quote_issues FROM PUBLIC,anon,authenticated;
GRANT SELECT,INSERT ON gw_private.basket_quote_requests,gw_private.basket_quote_request_lines,gw_private.basket_quote_issues TO service_role;
CREATE POLICY quote_requests_service ON gw_private.basket_quote_requests TO service_role USING(true) WITH CHECK(true);
CREATE POLICY quote_request_lines_service ON gw_private.basket_quote_request_lines TO service_role USING(true) WITH CHECK(true);
CREATE POLICY quote_issues_service ON gw_private.basket_quote_issues TO service_role USING(true) WITH CHECK(true);

CREATE FUNCTION public.gw_request_basket_quote_candidate(
 p_customer uuid,p_request_key uuid,p_name text,p_email text,p_phone text,p_items jsonb
) RETURNS jsonb LANGUAGE plpgsql SECURITY INVOKER SET search_path='' AS $$
DECLARE req gw_private.basket_quote_requests%ROWTYPE; items jsonb; x jsonb; p public.products%ROWTYPE; n integer; rid uuid;
BEGIN
 IF p_customer IS NULL OR p_request_key IS NULL OR length(trim(coalesce(p_name,''))) NOT BETWEEN 2 AND 150 OR length(trim(coalesce(p_phone,''))) NOT BETWEEN 5 AND 40 OR position('@' IN coalesce(p_email,''))<2 THEN RAISE EXCEPTION 'INVALID_CUSTOMER'; END IF;
 IF jsonb_typeof(p_items) IS DISTINCT FROM 'array' OR jsonb_array_length(p_items) NOT BETWEEN 1 AND 100 THEN RAISE EXCEPTION 'INVALID_ITEMS'; END IF;
 IF EXISTS(SELECT 1 FROM jsonb_array_elements(p_items) e WHERE jsonb_typeof(e)<>'object' OR coalesce(e->>'public_sku','') !~ '^GW-[A-Z0-9]{8}$' OR coalesce(e->>'quantity','') !~ '^[1-9][0-9]?$') THEN RAISE EXCEPTION 'INVALID_ITEMS'; END IF;
 IF (SELECT count(DISTINCT e->>'public_sku') FROM jsonb_array_elements(p_items) e)<>jsonb_array_length(p_items) THEN RAISE EXCEPTION 'DUPLICATE_ITEM'; END IF;
 SELECT jsonb_agg(jsonb_build_object('public_sku',e->>'public_sku','quantity',(e->>'quantity')::int) ORDER BY e->>'public_sku') INTO items FROM jsonb_array_elements(p_items) e;
 INSERT INTO gw_private.basket_quote_requests(id,customer_id,request_key,customer_name,customer_email,customer_phone,requested_items)
 VALUES(gen_random_uuid(),p_customer,p_request_key,trim(p_name),trim(p_email),trim(p_phone),items)
 ON CONFLICT(customer_id,request_key) DO NOTHING RETURNING id INTO rid;
 IF rid IS NULL THEN
  SELECT * INTO STRICT req FROM gw_private.basket_quote_requests WHERE customer_id=p_customer AND request_key=p_request_key;
  IF req.requested_items IS DISTINCT FROM items OR req.customer_name IS DISTINCT FROM trim(p_name) OR req.customer_email IS DISTINCT FROM trim(p_email) OR req.customer_phone IS DISTINCT FROM trim(p_phone) THEN RAISE EXCEPTION 'REQUEST_CHANGED'; END IF;
  RETURN jsonb_build_object('request_id',req.id,'status','REQUESTED','replay',true);
 END IF;
 FOR x IN SELECT * FROM jsonb_array_elements(items) LOOP
  SELECT * INTO STRICT p FROM public.products WHERE public_sku=x->>'public_sku' AND active IS TRUE FOR SHARE;
  INSERT INTO gw_private.basket_quote_request_lines(request_id,product_id,sku,product_name,quantity)
  VALUES(rid,p.id,p.public_sku,p.name,(x->>'quantity')::int);
 END LOOP;
 RETURN jsonb_build_object('request_id',rid,'status','REQUESTED','replay',false);
END $$;

CREATE FUNCTION public.gw_issue_basket_quote_candidate(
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
  IF price IS NULL OR price<=0 OR price>1000000 OR price<>round(price,2) OR until_at IS NULL OR until_at<=now_at OR until_at>p_valid_until THEN RAISE EXCEPTION 'INVALID_REVIEWED_PRICE_OR_VALIDITY'; END IF;
  INSERT INTO gw_private.basket_quote_lines(quote_id,revision,line_id,product_id,sku,product_name,requested_quantity,confirmed_quantity,unit_price,valid_until)
  VALUES(req.id,rev,l.line_id,l.product_id,l.sku,l.product_name,l.quantity,qty,price,until_at);
 END LOOP;
 INSERT INTO gw_private.basket_quote_issues(quote_id,revision,issued_by) VALUES(req.id,rev,p_staff);
 RETURN jsonb_build_object('quote_id',req.id,'revision',rev,'expires_at',p_valid_until);
END $$;

CREATE FUNCTION public.gw_read_basket_quote_candidate(p_request uuid,p_customer uuid)
 RETURNS jsonb LANGUAGE plpgsql SECURITY INVOKER SET search_path='' AS $$
DECLARE req gw_private.basket_quote_requests%ROWTYPE; q gw_private.basket_quotes%ROWTYPE; lines jsonb;
BEGIN
 SELECT * INTO STRICT req FROM gw_private.basket_quote_requests WHERE id=p_request AND customer_id=p_customer;
 SELECT * INTO q FROM gw_private.basket_quotes WHERE id=req.id;
 IF NOT FOUND THEN RETURN jsonb_build_object('request_id',req.id,'status','REQUESTED'); END IF;
 SELECT jsonb_agg(jsonb_build_object('line_id',line_id,'sku',sku,'product_name',product_name,'requested_quantity',requested_quantity,'confirmed_quantity',confirmed_quantity,'unit_price',CASE WHEN confirmed_quantity>0 THEN unit_price ELSE NULL END,'valid_until',valid_until) ORDER BY line_id)
 INTO lines FROM gw_private.basket_quote_lines WHERE quote_id=q.id AND revision=q.revision;
 RETURN jsonb_build_object('quote_id',q.id,'revision',q.revision,'status',CASE WHEN q.status='SENT' AND q.expires_at<=clock_timestamp() THEN 'EXPIRED' ELSE q.status END,'expires_at',q.expires_at,'lines',lines,'order_id',q.order_id);
END $$;
REVOKE ALL ON FUNCTION public.gw_request_basket_quote_candidate(uuid,uuid,text,text,text,jsonb),public.gw_issue_basket_quote_candidate(uuid,uuid,integer,jsonb,timestamptz),public.gw_read_basket_quote_candidate(uuid,uuid) FROM PUBLIC,anon,authenticated;
GRANT EXECUTE ON FUNCTION public.gw_request_basket_quote_candidate(uuid,uuid,text,text,text,jsonb),public.gw_issue_basket_quote_candidate(uuid,uuid,integer,jsonb,timestamptz),public.gw_read_basket_quote_candidate(uuid,uuid) TO service_role;
