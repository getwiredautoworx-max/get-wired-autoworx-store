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
CREATE FUNCTION public.gw_accept_basket_quote_candidate(
 p_quote uuid,p_revision integer,p_customer uuid,p_selection jsonb,p_method text,p_rate uuid,
 p_expected_total numeric,p_policy text,p_terms boolean,p_returns boolean
) RETURNS jsonb LANGUAGE plpgsql SECURITY INVOKER SET search_path='' AS $$
DECLARE q gw_private.basket_quotes%ROWTYPE; r gw_private.basket_delivery_rates%ROWTYPE; l gw_private.basket_quote_lines%ROWTYPE;
 x jsonb; sel jsonb; qty int; subtotal numeric:=0; units int:=0; packaging numeric:=0; delivery numeric:=0; total numeric; address text; oid uuid; ono bigint; cid uuid; receipt jsonb; at_time timestamptz;
BEGIN
 IF p_customer IS NULL OR p_revision IS NULL OR p_terms IS DISTINCT FROM true OR p_returns IS DISTINCT FROM true OR p_policy IS DISTINCT FROM 'GW-TERMS-RETURNS-2026-12-10-165770c3-4dbe5daf' THEN RAISE EXCEPTION 'POLICY_OR_IDENTITY_REQUIRED'; END IF;
 IF p_method IS NULL OR p_method NOT IN ('pickup','delivery') OR (p_method='pickup' AND p_rate IS NOT NULL) THEN RAISE EXCEPTION 'INVALID_FULFILMENT'; END IF;
 IF jsonb_typeof(p_selection) IS DISTINCT FROM 'array' OR jsonb_array_length(p_selection) NOT BETWEEN 1 AND 100 THEN RAISE EXCEPTION 'INVALID_SELECTION'; END IF;
 IF EXISTS(SELECT 1 FROM jsonb_array_elements(p_selection) e WHERE jsonb_typeof(e)<>'object' OR coalesce(e->>'quantity','') !~ '^[1-9][0-9]?$' OR coalesce(e->>'line_id','') !~ '^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$') THEN RAISE EXCEPTION 'INVALID_SELECTION'; END IF;
 IF (SELECT count(DISTINCT (e->>'line_id')::uuid) FROM jsonb_array_elements(p_selection) e)<>jsonb_array_length(p_selection) THEN RAISE EXCEPTION 'DUPLICATE_LINE'; END IF;
 SELECT jsonb_agg(jsonb_build_object('line_id',(e->>'line_id')::uuid,'quantity',(e->>'quantity')::int) ORDER BY (e->>'line_id')::uuid) INTO sel FROM jsonb_array_elements(p_selection) e;
 SELECT * INTO STRICT q FROM gw_private.basket_quotes WHERE id=p_quote AND customer_id=p_customer FOR UPDATE;
 IF q.revision IS DISTINCT FROM p_revision THEN RAISE EXCEPTION 'SUPERSEDED_QUOTE'; END IF;
 IF q.status='ACCEPTED' THEN
  IF q.accepted_selection IS DISTINCT FROM jsonb_build_object('items',sel,'rate',p_rate) OR q.accepted_method IS DISTINCT FROM p_method OR q.accepted_total IS DISTINCT FROM p_expected_total THEN RAISE EXCEPTION 'ACCEPTANCE_CHANGED'; END IF;
  RETURN jsonb_build_object('order_id',q.order_id,'total',q.accepted_total,'replay',true);
 END IF;
 at_time:=clock_timestamp();
 IF q.status<>'SENT' OR q.expires_at<=at_time THEN RAISE EXCEPTION 'QUOTE_EXPIRED_OR_CLOSED'; END IF;
 FOR x IN SELECT * FROM jsonb_array_elements(sel) LOOP
  qty:=(x->>'quantity')::int;
  SELECT * INTO STRICT l FROM gw_private.basket_quote_lines WHERE quote_id=q.id AND revision=q.revision AND line_id=(x->>'line_id')::uuid;
  IF l.confirmed_quantity<qty OR l.valid_until<=at_time THEN RAISE EXCEPTION 'CONFIRMATION_REQUIRED'; END IF;
  IF NOT EXISTS(SELECT 1 FROM public.products p WHERE p.id=l.product_id AND p.public_sku=l.sku AND p.active IS TRUE FOR SHARE) THEN RAISE EXCEPTION 'PRODUCT_IDENTITY_UNAVAILABLE'; END IF;
  subtotal:=subtotal+l.unit_price*qty; units:=units+qty;
 END LOOP;
 IF p_method='delivery' THEN
  SELECT * INTO STRICT r FROM gw_private.basket_delivery_rates WHERE quote_id=q.id AND revision=q.revision AND rate_id=p_rate;
  IF r.expires_at<=at_time OR r.selection IS DISTINCT FROM sel THEN RAISE EXCEPTION 'DELIVERY_REQUOTE_REQUIRED'; END IF;
  packaging:=units*35; delivery:=r.fee; address:=r.address;
 ELSE address:='Customer pickup from Get Wired AutoWorx'; END IF;
 total:=subtotal+packaging+delivery;
 IF p_expected_total IS DISTINCT FROM total OR total<=0 THEN RAISE EXCEPTION 'TOTAL_CHANGED'; END IF;
 -- The live customers table has a partial unique index on auth_user_id.
 -- Link orders to the verified account, never to a client-supplied customer ID or email match.
 INSERT INTO public.customers(auth_user_id,name,email,phone) VALUES(p_customer,q.customer_name,q.customer_email,q.customer_phone)
 ON CONFLICT(auth_user_id) WHERE auth_user_id IS NOT NULL DO UPDATE SET name=EXCLUDED.name,email=EXCLUDED.email,phone=EXCLUDED.phone RETURNING id INTO cid;
 INSERT INTO public.orders(customer_id,customer_name,customer_email,customer_phone,delivery_address,subtotal,packaging_fee,delivery_fee,total,payment_method,payment_status,order_status,delivery_method,delivery_quote,policy_acknowledged_at,policy_version,policy_acknowledged_by,terms_accepted,returns_accepted)
 VALUES(cid,q.customer_name,q.customer_email,q.customer_phone,address,subtotal,packaging,delivery,total,'direct_eft','pending','pending',p_method,CASE WHEN p_method='delivery' THEN jsonb_build_object('rate_id',p_rate,'price',delivery) ELSE NULL END,at_time,p_policy,p_customer,true,true)
 RETURNING id,order_number INTO oid,ono;
 UPDATE public.orders SET payment_reference='GW-'||ono WHERE id=oid;
 FOR x IN SELECT * FROM jsonb_array_elements(sel) LOOP
  SELECT * INTO STRICT l FROM gw_private.basket_quote_lines WHERE quote_id=q.id AND revision=q.revision AND line_id=(x->>'line_id')::uuid;
  qty:=(x->>'quantity')::int;
  INSERT INTO public.order_items(order_id,product_id,sku,product_name,quantity,unit_price,line_total)
  VALUES(oid,l.product_id,l.sku,l.product_name,qty,l.unit_price,l.unit_price*qty);
 END LOOP;
 UPDATE gw_private.basket_quotes SET status='ACCEPTED',order_id=oid,accepted_selection=jsonb_build_object('items',sel,'rate',p_rate),accepted_total=total,accepted_method=p_method WHERE id=q.id;
 RETURN jsonb_build_object('order_id',oid,'order_number',ono,'total',total,'subtotal',subtotal,'packaging_fee',packaging,'delivery_fee',delivery,'payment_status','pending','replay',false);
END $$;
REVOKE ALL ON FUNCTION public.gw_accept_basket_quote_candidate(uuid,integer,uuid,jsonb,text,uuid,numeric,text,boolean,boolean) FROM PUBLIC,anon,authenticated;
GRANT EXECUTE ON FUNCTION public.gw_accept_basket_quote_candidate(uuid,integer,uuid,jsonb,text,uuid,numeric,text,boolean,boolean) TO service_role;
