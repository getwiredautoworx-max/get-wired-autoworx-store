-- Review only: authenticated portal access via service-role RPCs.
-- Do not expose private tables to browser clients. Every identity is supplied by the verified server.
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
CREATE OR REPLACE FUNCTION public.gw_list_customer_orders_candidate(p_customer uuid,p_offset integer DEFAULT 0)
RETURNS jsonb LANGUAGE plpgsql SECURITY INVOKER SET search_path='' AS $$
BEGIN
 IF p_customer IS NULL OR p_offset IS NULL OR p_offset NOT BETWEEN 0 AND 10000 THEN RAISE EXCEPTION 'INVALID_REQUEST'; END IF;
 RETURN coalesce((SELECT jsonb_agg(to_jsonb(x) ORDER BY x.order_number DESC) FROM
 (SELECT o.id AS order_id,o.order_number,o.created_at,o.total,o.payment_status,o.order_status,o.delivery_method
 FROM public.orders o WHERE o.policy_acknowledged_by=p_customer OR (o.policy_acknowledged_by IS NULL AND EXISTS(SELECT 1 FROM public.customers c WHERE c.id=o.customer_id AND c.auth_user_id=p_customer))
 ORDER BY o.order_number DESC LIMIT 50 OFFSET p_offset)x),'[]'::jsonb);
END $$;
CREATE OR REPLACE FUNCTION public.gw_customer_order_detail_candidate(p_customer uuid,p_order uuid)
RETURNS jsonb LANGUAGE plpgsql SECURITY INVOKER SET search_path='' AS $$
DECLARE result jsonb; lines jsonb;
BEGIN
 SELECT jsonb_build_object('order_id',o.id,'order_number',o.order_number,'created_at',o.created_at,'subtotal',o.subtotal,'packaging_fee',o.packaging_fee,'delivery_fee',o.delivery_fee,'total',o.total,'payment_status',o.payment_status,'order_status',o.order_status,'delivery_method',o.delivery_method)
 INTO STRICT result FROM public.orders o WHERE o.id=p_order AND (o.policy_acknowledged_by=p_customer OR (o.policy_acknowledged_by IS NULL AND EXISTS(SELECT 1 FROM public.customers c WHERE c.id=o.customer_id AND c.auth_user_id=p_customer)));
 SELECT coalesce(jsonb_agg(jsonb_build_object('sku',i.sku,'product_name',i.product_name,'quantity',i.quantity,'unit_price',i.unit_price,'line_total',i.line_total) ORDER BY i.id),'[]'::jsonb)
 INTO lines FROM public.order_items i WHERE i.order_id=p_order;
 RETURN result||jsonb_build_object('items',lines);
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
REVOKE ALL ON FUNCTION public.gw_list_customer_baskets_candidate(uuid,integer),public.gw_list_customer_orders_candidate(uuid,integer),public.gw_customer_order_detail_candidate(uuid,uuid),public.gw_list_owner_baskets_candidate(uuid,integer),public.gw_owner_basket_detail_candidate(uuid,uuid) FROM PUBLIC,anon,authenticated;
GRANT EXECUTE ON FUNCTION public.gw_list_customer_baskets_candidate(uuid,integer),public.gw_list_customer_orders_candidate(uuid,integer),public.gw_customer_order_detail_candidate(uuid,uuid),public.gw_list_owner_baskets_candidate(uuid,integer),public.gw_owner_basket_detail_candidate(uuid,uuid) TO service_role;
