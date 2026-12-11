-- Isolated review candidate. No deployment or live migration authorised.
-- A trusted authenticated server writes the reviewed quote, supplier confirmations and delivery binding.
-- Only service_role can access these tables/functions. Customer and staff IDs MUST come from verified sessions.
CREATE SCHEMA IF NOT EXISTS gw_private;
CREATE TABLE gw_private.basket_quotes (
 id uuid PRIMARY KEY, customer_id uuid NOT NULL REFERENCES auth.users(id),
 revision integer NOT NULL CHECK(revision>0), status text NOT NULL CHECK(status IN ('SENT','ACCEPTED','CANCELLED')),
 issued_at timestamptz NOT NULL, expires_at timestamptz NOT NULL,
 customer_name text NOT NULL, customer_email text NOT NULL, customer_phone text NOT NULL,
 order_id uuid UNIQUE REFERENCES public.orders(id), accepted_selection jsonb, accepted_total numeric, accepted_method text,
 CHECK(expires_at>issued_at AND expires_at<=issued_at+interval '7 days'),
 CHECK((status='ACCEPTED')=(order_id IS NOT NULL)),
 CHECK((order_id IS NULL)=(accepted_selection IS NULL))
);
CREATE TABLE gw_private.basket_quote_lines (
 quote_id uuid NOT NULL REFERENCES gw_private.basket_quotes(id), revision integer NOT NULL,
 line_id uuid NOT NULL, product_id uuid NOT NULL REFERENCES public.products(id), sku text NOT NULL CHECK(sku ~ '^GW-[A-Z0-9]{8}$'),
 product_name text NOT NULL, requested_quantity int NOT NULL CHECK(requested_quantity BETWEEN 1 AND 99),
 confirmed_quantity int NOT NULL CHECK(confirmed_quantity BETWEEN 0 AND requested_quantity),
 unit_price numeric NOT NULL CHECK(unit_price>0 AND unit_price<=1000000 AND unit_price=round(unit_price,2)),
 valid_until timestamptz NOT NULL, PRIMARY KEY(quote_id,revision,line_id), UNIQUE(quote_id,revision,sku)
);
CREATE TABLE gw_private.basket_delivery_rates (
 quote_id uuid NOT NULL REFERENCES gw_private.basket_quotes(id), revision integer NOT NULL,
 rate_id uuid NOT NULL, selection jsonb NOT NULL, address text NOT NULL CHECK(length(trim(address))>0),
 fee numeric NOT NULL CHECK(fee>=0 AND fee=round(fee,2)), expires_at timestamptz NOT NULL,
 PRIMARY KEY(quote_id,revision,rate_id)
);
ALTER TABLE gw_private.basket_quotes ENABLE ROW LEVEL SECURITY;
ALTER TABLE gw_private.basket_quote_lines ENABLE ROW LEVEL SECURITY;
ALTER TABLE gw_private.basket_delivery_rates ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON gw_private.basket_quotes,gw_private.basket_quote_lines,gw_private.basket_delivery_rates FROM PUBLIC,anon,authenticated;
GRANT USAGE ON SCHEMA gw_private TO service_role;
GRANT SELECT,INSERT,UPDATE ON gw_private.basket_quotes,gw_private.basket_quote_lines,gw_private.basket_delivery_rates TO service_role;
CREATE POLICY basket_quotes_service ON gw_private.basket_quotes TO service_role USING(true) WITH CHECK(true);
CREATE POLICY basket_lines_service ON gw_private.basket_quote_lines TO service_role USING(true) WITH CHECK(true);
CREATE POLICY basket_rates_service ON gw_private.basket_delivery_rates TO service_role USING(true) WITH CHECK(true);
-- The trusted owner adapter must lock the parent before changing a quote revision or line.
-- Accepted revisions cannot be edited, including by a racing supplier response.
CREATE FUNCTION gw_private.guard_basket_revision() RETURNS trigger LANGUAGE plpgsql SECURITY INVOKER SET search_path='' AS $$
DECLARE q gw_private.basket_quotes%ROWTYPE; qid uuid;
BEGIN
 qid:=CASE WHEN TG_OP='DELETE' THEN OLD.quote_id ELSE NEW.quote_id END;
 IF TG_OP='UPDATE' AND NEW.quote_id IS DISTINCT FROM OLD.quote_id THEN RAISE EXCEPTION 'QUOTE_ID_IMMUTABLE'; END IF;
 SELECT * INTO STRICT q FROM gw_private.basket_quotes WHERE id=qid FOR UPDATE;
 IF q.status<>'SENT' THEN RAISE EXCEPTION 'QUOTE_LOCKED'; END IF;
 IF TG_OP='DELETE' THEN RETURN OLD; END IF;
 RETURN NEW;
END $$;
REVOKE ALL ON FUNCTION gw_private.guard_basket_revision() FROM PUBLIC,anon,authenticated;
GRANT EXECUTE ON FUNCTION gw_private.guard_basket_revision() TO service_role;
CREATE TRIGGER lock_basket_lines BEFORE INSERT OR UPDATE OR DELETE ON gw_private.basket_quote_lines FOR EACH ROW EXECUTE FUNCTION gw_private.guard_basket_revision();
CREATE TRIGGER lock_basket_rates BEFORE INSERT OR UPDATE OR DELETE ON gw_private.basket_delivery_rates FOR EACH ROW EXECUTE FUNCTION gw_private.guard_basket_revision();
CREATE FUNCTION gw_private.guard_accepted_basket() RETURNS trigger LANGUAGE plpgsql SECURITY INVOKER SET search_path='' AS $$
BEGIN
 IF OLD.status='ACCEPTED' AND NEW IS DISTINCT FROM OLD THEN RAISE EXCEPTION 'QUOTE_LOCKED'; END IF;
 IF NEW.id IS DISTINCT FROM OLD.id OR NEW.customer_id IS DISTINCT FROM OLD.customer_id OR NEW.revision<OLD.revision THEN RAISE EXCEPTION 'QUOTE_ID_OR_REVISION_INVALID'; END IF;
 RETURN NEW;
END $$;
REVOKE ALL ON FUNCTION gw_private.guard_accepted_basket() FROM PUBLIC,anon,authenticated;
GRANT EXECUTE ON FUNCTION gw_private.guard_accepted_basket() TO service_role;
CREATE TRIGGER lock_accepted_basket BEFORE UPDATE ON gw_private.basket_quotes FOR EACH ROW EXECUTE FUNCTION gw_private.guard_accepted_basket();
-- Exact reviewed catalogue, quote-only. No public product activation or order creation.
CREATE TABLE gw_private.basket_quote_eligible_products (
 product_id uuid PRIMARY KEY REFERENCES public.products(id),
 public_sku text NOT NULL UNIQUE CHECK(public_sku ~ '^GW-[0-9A-F]{8}$'),
 source_sha256 text NOT NULL CHECK(source_sha256='168bf9229175370ac33d601170058fba2a79fa98a84c079723b6d90aa722a340')
);
ALTER TABLE gw_private.basket_quote_eligible_products ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON gw_private.basket_quote_eligible_products FROM PUBLIC,anon,authenticated,service_role;
GRANT SELECT ON gw_private.basket_quote_eligible_products TO service_role;
CREATE POLICY quote_eligible_server ON gw_private.basket_quote_eligible_products FOR SELECT TO service_role USING(true);
INSERT INTO gw_private.basket_quote_eligible_products(product_id,public_sku,source_sha256)
SELECT p.id,p.public_sku,'168bf9229175370ac33d601170058fba2a79fa98a84c079723b6d90aa722a340'
FROM public.products p JOIN (
 SELECT x.public_sku,x.preview_reference FROM gw_private.catalogue_transfer_parts_20261211 t CROSS JOIN LATERAL jsonb_to_recordset(t.payload::jsonb) x(public_sku text,preview_reference text)
 WHERE t.part_name LIKE 'products-%'
) s ON p.public_sku=s.public_sku AND p.specifications->>'Catalogue reference'=s.preview_reference;
DO $check$ BEGIN
 IF (SELECT count(*) FROM gw_private.basket_quote_eligible_products)<>3726 THEN RAISE EXCEPTION 'REVIEWED_QUOTE_ELIGIBILITY_COUNT_MISMATCH'; END IF;
END $check$;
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
  SELECT * INTO STRICT p FROM public.products WHERE public_sku=x->>'public_sku' AND EXISTS(SELECT 1 FROM gw_private.basket_quote_eligible_products e WHERE e.product_id=products.id AND e.public_sku=products.public_sku) FOR SHARE;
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
CREATE FUNCTION public.gw_list_customer_baskets_candidate(p_customer uuid,p_offset integer DEFAULT 0)
RETURNS jsonb LANGUAGE plpgsql SECURITY INVOKER SET search_path='' AS $$
BEGIN
 IF p_customer IS NULL OR p_offset IS NULL OR p_offset NOT BETWEEN 0 AND 10000 THEN RAISE EXCEPTION 'INVALID_REQUEST'; END IF;
 RETURN coalesce((SELECT jsonb_agg(to_jsonb(x) ORDER BY x.created_at DESC,x.request_id) FROM
 (SELECT r.id AS request_id,r.created_at,coalesce(q.revision,0) AS revision,
 CASE WHEN q.status='SENT' AND q.expires_at<=clock_timestamp() THEN 'EXPIRED' ELSE coalesce(q.status,'REQUESTED') END AS status,
 q.expires_at,q.order_id FROM gw_private.basket_quote_requests r LEFT JOIN gw_private.basket_quotes q ON q.id=r.id
 WHERE r.customer_id=p_customer ORDER BY r.created_at DESC,r.id LIMIT 50 OFFSET p_offset)x),'[]'::jsonb);
END $$;
CREATE FUNCTION public.gw_list_owner_baskets_candidate(p_staff uuid,p_offset integer DEFAULT 0)
RETURNS jsonb LANGUAGE plpgsql SECURITY INVOKER SET search_path='' AS $$
BEGIN
 IF NOT EXISTS(SELECT 1 FROM public.veyron_admin_users WHERE user_id=p_staff AND enabled AND role IN ('owner','admin')) THEN RAISE EXCEPTION 'OWNER_REQUIRED'; END IF;
 IF p_offset IS NULL OR p_offset NOT BETWEEN 0 AND 10000 THEN RAISE EXCEPTION 'INVALID_REQUEST'; END IF;
 RETURN coalesce((SELECT jsonb_agg(to_jsonb(x) ORDER BY x.created_at DESC,x.request_id) FROM
 (SELECT r.id AS request_id,r.created_at,r.customer_name,coalesce(q.revision,0) AS revision,
 CASE WHEN q.status='SENT' AND q.expires_at<=clock_timestamp() THEN 'EXPIRED' ELSE coalesce(q.status,'REQUESTED') END AS status,
 q.expires_at,q.order_id,(SELECT count(*) FROM gw_private.basket_quote_request_lines l WHERE l.request_id=r.id) AS line_count
 FROM gw_private.basket_quote_requests r LEFT JOIN gw_private.basket_quotes q ON q.id=r.id
 ORDER BY r.created_at DESC,r.id LIMIT 50 OFFSET p_offset)x),'[]'::jsonb);
END $$;
CREATE FUNCTION public.gw_owner_basket_detail_candidate(p_staff uuid,p_request uuid)
RETURNS jsonb LANGUAGE plpgsql SECURITY INVOKER SET search_path='' AS $$
DECLARE r gw_private.basket_quote_requests%ROWTYPE; q gw_private.basket_quotes%ROWTYPE; lines jsonb;
BEGIN
 IF NOT EXISTS(SELECT 1 FROM public.veyron_admin_users WHERE user_id=p_staff AND enabled AND role IN ('owner','admin')) THEN RAISE EXCEPTION 'OWNER_REQUIRED'; END IF;
 SELECT * INTO STRICT r FROM gw_private.basket_quote_requests WHERE id=p_request;
 SELECT * INTO q FROM gw_private.basket_quotes WHERE id=r.id;
 SELECT jsonb_agg(jsonb_build_object('line_id',l.line_id,'sku',l.sku,'product_name',l.product_name,'requested_quantity',l.quantity,'confirmed_quantity',c.confirmed_quantity,'unit_price',c.unit_price,'valid_until',c.valid_until) ORDER BY l.sku)
 INTO lines FROM gw_private.basket_quote_request_lines l LEFT JOIN gw_private.basket_quote_lines c ON c.quote_id=r.id AND c.revision=q.revision AND c.line_id=l.line_id WHERE l.request_id=r.id;
 RETURN jsonb_build_object('request_id',r.id,'customer_name',r.customer_name,'customer_email',r.customer_email,'customer_phone',r.customer_phone,'created_at',r.created_at,'status',coalesce(q.status,'REQUESTED'),'revision',coalesce(q.revision,0),'expires_at',q.expires_at,'order_id',q.order_id,'lines',coalesce(lines,'[]'::jsonb));
END $$;
REVOKE ALL ON FUNCTION public.gw_list_customer_baskets_candidate(uuid,integer),public.gw_list_owner_baskets_candidate(uuid,integer),public.gw_owner_basket_detail_candidate(uuid,uuid) FROM PUBLIC,anon,authenticated;
GRANT EXECUTE ON FUNCTION public.gw_list_customer_baskets_candidate(uuid,integer),public.gw_list_owner_baskets_candidate(uuid,integer),public.gw_owner_basket_detail_candidate(uuid,uuid) TO service_role;

