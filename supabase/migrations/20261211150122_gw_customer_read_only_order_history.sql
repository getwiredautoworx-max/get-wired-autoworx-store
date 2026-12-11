CREATE FUNCTION public.gw_list_customer_orders_candidate(p_customer uuid,p_offset integer DEFAULT 0)
RETURNS jsonb LANGUAGE plpgsql SECURITY INVOKER SET search_path='' AS $$
BEGIN
 IF p_customer IS NULL OR p_offset IS NULL OR p_offset NOT BETWEEN 0 AND 10000 THEN RAISE EXCEPTION 'INVALID_REQUEST'; END IF;
 RETURN coalesce((SELECT jsonb_agg(to_jsonb(x) ORDER BY x.order_number DESC) FROM
 (SELECT o.id AS order_id,o.order_number,o.created_at,o.total,o.payment_status,o.order_status,o.delivery_method
 FROM public.orders o WHERE o.policy_acknowledged_by=p_customer OR (o.policy_acknowledged_by IS NULL AND EXISTS(SELECT 1 FROM public.customers c WHERE c.id=o.customer_id AND c.auth_user_id=p_customer))
 ORDER BY o.order_number DESC LIMIT 50 OFFSET p_offset)x),'[]'::jsonb);
END $$;
CREATE FUNCTION public.gw_customer_order_detail_candidate(p_customer uuid,p_order uuid)
RETURNS jsonb LANGUAGE plpgsql SECURITY INVOKER SET search_path='' AS $$
DECLARE result jsonb; lines jsonb;
BEGIN
 SELECT jsonb_build_object('order_id',o.id,'order_number',o.order_number,'created_at',o.created_at,'subtotal',o.subtotal,'packaging_fee',o.packaging_fee,'delivery_fee',o.delivery_fee,'total',o.total,'payment_status',o.payment_status,'order_status',o.order_status,'delivery_method',o.delivery_method)
 INTO STRICT result FROM public.orders o WHERE o.id=p_order AND (o.policy_acknowledged_by=p_customer OR (o.policy_acknowledged_by IS NULL AND EXISTS(SELECT 1 FROM public.customers c WHERE c.id=o.customer_id AND c.auth_user_id=p_customer)));
 SELECT coalesce(jsonb_agg(jsonb_build_object('sku',i.sku,'product_name',i.product_name,'quantity',i.quantity,'unit_price',i.unit_price,'line_total',i.line_total) ORDER BY i.id),'[]'::jsonb)
 INTO lines FROM public.order_items i WHERE i.order_id=p_order;
 RETURN result||jsonb_build_object('items',lines);
END $$;

REVOKE ALL ON FUNCTION public.gw_list_customer_orders_candidate(uuid,integer),public.gw_customer_order_detail_candidate(uuid,uuid) FROM PUBLIC,anon,authenticated;
GRANT EXECUTE ON FUNCTION public.gw_list_customer_orders_candidate(uuid,integer),public.gw_customer_order_detail_candidate(uuid,uuid) TO service_role;
