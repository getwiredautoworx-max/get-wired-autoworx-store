import {readFile} from "node:fs/promises";
import assert from "node:assert/strict";
const html=await readFile("checkout-v2.html","utf8");
const edge=await readFile("supabase/functions/store-checkout/index.ts","utf8");
const audit=await readFile("supabase/migrations/20261210180001_two_policy_acknowledgements.sql","utf8");
const pickup=await readFile("supabase/migrations/20261210180000_free_pickup_packaging.sql","utf8");
for(const id of ["termsAccepted","returnsAccepted"]){const m=html.match(new RegExp('<input id="'+id+'"[^>]+>'));assert(m&&/required/.test(m[0])&&!/\\bchecked\\b/.test(m[0]));}
assert(html.includes("p_returns_accepted"));
assert(edge.includes("payload.p_returns_accepted !== true"));
assert(audit.includes("returns_accepted = true"));
assert(audit.includes("p_order_payload->'p_returns_accepted' IS DISTINCT FROM 'true'::jsonb"));
for(const s of [html,edge,audit])assert(s.includes("GW-TERMS-RETURNS-2026-12-10-165770c3-4dbe5daf"));
assert(html.includes("value==='pickup'?0:cart.reduce"));
assert(pickup.includes("CASE WHEN lower(p_delivery_method) = 'pickup' THEN 0 ELSE v_item_count * 35.00 END"));
console.log("CHECKOUT_POLICY_PICKUP_SOURCE_PASS");
