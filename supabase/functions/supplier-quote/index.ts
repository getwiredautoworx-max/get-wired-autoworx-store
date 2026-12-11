import "jsr:@supabase/functions-js/edge-runtime.d.ts";
import { createClient } from "npm:@supabase/supabase-js@2";
import { chooseSupplierCandidate } from "../_shared/supplier-routing.mjs";
import { requestQuantity, legacyOfferTotals } from "../_shared/legacy-quote-policy.mjs";

const url = Deno.env.get("SUPABASE_URL")!;
const secret = JSON.parse(Deno.env.get("SUPABASE_SECRET_KEYS")!).default;
const db = createClient(url, secret);
const qdb = db.schema("gw_private");
const PURCHASE_POLICY_VERSION="GW-TERMS-RETURNS-2026-12-10-165770c3-4dbe5daf";
const PURCHASE_NOTICE="Confirm part suitability. Professional installation is required where specified. Special-order restrictions, product-specific warranty conditions, lawful buying credit, return costs and restocking conditions apply. Statutory rights remain unaffected.";

const json = (x: unknown, status=200) => new Response(JSON.stringify(x), {
  status,
  headers: {"content-type":"application/json","cache-control":"no-store","access-control-allow-origin":"*","access-control-allow-headers":"authorization, x-client-info, apikey, content-type","access-control-allow-methods":"GET,POST,OPTIONS"}
});

async function owner(req: Request) {
  const h=req.headers.get("authorization")||"";
  if(!h.startsWith("Bearer ")) return null;
  const token=h.slice(7);
  const uc=createClient(url,Deno.env.get("SUPABASE_PUBLISHABLE_KEY")||secret,{global:{headers:{Authorization:`Bearer ${token}`} }});
  const {data,error}=await uc.auth.getUser(token);
  if(error||!data.user) return null;
  const {data:a}=await db.from("veyron_admin_users").select("user_id,role,enabled")
    .eq("user_id",data.user.id).eq("enabled",true).maybeSingle();
  return a ? {user:data.user,role:a.role} : null;
}

const qno=()=>{const d=new Date().toISOString().replace(/[-:TZ.]/g,"").slice(0,14);return `GWQ-${d}-${crypto.randomUUID().slice(0,6).toUpperCase()}`;};
const event=async(id:string,type:string,details:Record<string,unknown>={},actor?:string)=>
  qdb.from("quote_events").insert({quote_request_id:id,event_type:type,details,actor_user_id:actor||null});

Deno.serve(async req=>{
  if(req.method==="OPTIONS") return json({ok:true});
  try{
    const u=new URL(req.url);
    const b=req.method==="POST"?await req.json().catch(()=>({})):{};
    const action=String(b.action||u.searchParams.get("action")||"");

    if(req.method==="POST"&&action==="create_request"){
      const sku=String(b.public_sku||"").trim(), name=String(b.customer_name||"").trim();
      let qty; try {qty=requestQuantity(b.quantity??1)} catch(e) {return json({ok:false,error:(e as Error).message},400)}
      if(!sku||!name) return json({ok:false,error:"Product SKU and customer name are required."},400);
      const {data:p,error:pe}=await db.from("products").select("id,public_sku,name,active").eq("public_sku",sku).eq("active",true).maybeSingle();
      if(pe||!p) return json({ok:false,error:"Product could not be verified."},404);
      const {data:codeMappings,error:cmErr}=await qdb.from("product_supplier_codes")
        .select("supplier_id").eq("product_id",p.id).not("supplier_id","is",null);
      if(cmErr) throw cmErr;
      const {data:catalogMappings,error:smErr}=await qdb.from("supplier_catalog_items")
        .select("supplier_id").eq("public_product_id",p.id).eq("active",true);
      if(smErr) throw smErr;
      const supplierResolution=chooseSupplierCandidate({
        productSupplierMappings:codeMappings||[],
        catalogItemMappings:catalogMappings||[]
      });
      let supplier=null;
      if(supplierResolution.supplierId){
        const {data:matchedSupplier,error:se}=await qdb.from("supplier_connections")
          .select("id,name,query_channel").eq("id",supplierResolution.supplierId).eq("active",true).maybeSingle();
        if(se) throw se;
        if(!matchedSupplier) return json({ok:false,error:"The product supplier mapping points to an inactive or missing supplier. Owner review is required."},409);
        supplier=matchedSupplier;
      }
      const {data:q,error}=await qdb.from("quote_requests").insert({
        quote_number:qno(),product_id:p.id,public_sku:p.public_sku,product_name:p.name,quantity:qty,
        vehicle_details:b.vehicle_details||{},customer_name:name,customer_email:b.customer_email||null,
        customer_phone:b.customer_phone||null,whatsapp_phone:b.whatsapp_phone||b.customer_phone||null,
        delivery_address:b.delivery_address||null,delivery_details:b.delivery_details||{},notes:b.notes||null,
        supplier_id:supplier?.id||null,status:"REQUESTED"
      }).select("id,quote_number,status,created_at").single();
      if(error) throw error;
      await event(q.id,"REQUESTED",{public_sku:p.public_sku,quantity:qty,supplier_selected:!!supplier,supplier_resolution:supplierResolution.reason});
      return json({ok:true,quote:q,supplier_selected:!!supplier,supplier_resolution:supplierResolution.reason});
    }

    if((req.method==="GET"||req.method==="POST")&&action==="customer_offer"){
      const token=String(req.method==="POST"?b.public_token:u.searchParams.get("token")||"");
      if(!token) return json({ok:false,error:"Offer access token required."},400);
      const {data:o,error:oe}=await qdb.from("quote_customer_offers")
        .select("id,quote_request_id,unit_selling_price,merchandise_total,packaging_total,delivery_total,vat_total,grand_total,currency,payment_terms,customer_message,sent_at,expires_at,accepted_at,policy_acceptance,fulfilment_method,fulfilment_address")
        .eq("public_token",token).order("created_at",{ascending:false}).limit(1).maybeSingle();
      if(oe) throw oe;
      if(!o) return json({ok:false,error:"Offer not found."},404);
      const {data:q,error:qe}=await qdb.from("quote_requests").select("id,quote_number,public_sku,product_name,quantity,status,expires_at").eq("id",o.quote_request_id).single();
      if(qe||!q) return json({ok:false,error:"Quote not found."},404);
      const {data:latest,error:latestError}=await qdb.from("quote_customer_offers").select("id").eq("quote_request_id",q.id).order("created_at",{ascending:false}).order("id",{ascending:false}).limit(1).maybeSingle();
      if(latestError) throw latestError;
      if(latest?.id!==o.id || !["pickup","delivery"].includes(o.fulfilment_method) || !o.expires_at || Date.parse(o.expires_at)<=Date.now() || !["QUOTED_TO_CUSTOMER","ACCEPTED_PAYMENT_PENDING"].includes(q.status)) return json({ok:false,error:"This quotation is no longer current. Please contact us for an updated quotation."},409);
      const {policy_acceptance,...publicOffer}=o;
      return json({ok:true,quote:q,offer:publicOffer,policy_version:PURCHASE_POLICY_VERSION,purchase_notice:PURCHASE_NOTICE,accepted_current_policy:policy_acceptance?.policy_version===PURCHASE_POLICY_VERSION&&policy_acceptance?.terms_accepted===true&&policy_acceptance?.returns_accepted===true,payment_link:null});
    }

    if(req.method==="POST"&&action==="accept_offer"){
      const token=String(b.public_token||"");
      if(!/^[a-f0-9]{64}$/.test(token)) return json({ok:false,error:"Valid offer access token required."},400);
      if(b.terms_accepted!==true||b.returns_accepted!==true||b.policy_version!==PURCHASE_POLICY_VERSION) return json({ok:false,error:"Please review and accept both current purchase policies."},400);
      if(typeof b.offer_id!=="string"||!/^[a-f0-9-]{36}$/i.test(b.offer_id)||typeof b.expected_total!=="number"||!Number.isFinite(b.expected_total)||b.expected_total<=0) return json({ok:false,error:"Invalid quotation review. Reload the quotation."},400);
      const {data,error}=await db.rpc("accept_store_quote_v2",{p_public_token:token,p_offer_id:b.offer_id,p_expected_total:b.expected_total,p_policy_version:PURCHASE_POLICY_VERSION,p_terms_accepted:true,p_returns_accepted:true});
      if(error) return json({ok:false,error:"The quotation could not be accepted. Reload or contact Get Wired AutoWorx."},409);
      return json({ok:true,offer:data,payment_required:true,payment_link:null});
    }

    const a=await owner(req);
    if(!a) return json({ok:false,error:"Owner/admin authorization required."},401);

    if(req.method==="GET"&&action==="list"){
      const {data,error}=await qdb.from("quote_requests").select("id,quote_number,public_sku,product_name,quantity,customer_name,customer_email,customer_phone,status,supplier_id,expires_at,created_at,updated_at").order("created_at",{ascending:false}).limit(100);
      if(error) throw error; return json({ok:true,quotes:data||[]});
    }

    if(req.method==="GET"&&action==="detail"){
      const id=u.searchParams.get("id"); if(!id) return json({ok:false,error:"Quote id required."},400);
      const [q,r,o,m,e,p,f,suppliers]=await Promise.all([
        qdb.from("quote_requests").select("*").eq("id",id).single(),
        qdb.from("supplier_quote_responses").select("*").eq("quote_request_id",id).order("received_at",{ascending:false}),
        qdb.from("quote_customer_offers").select("*").eq("quote_request_id",id).order("created_at",{ascending:false}),
        qdb.from("quote_messages").select("*").eq("quote_request_id",id).order("created_at",{ascending:false}),
        qdb.from("quote_events").select("*").eq("quote_request_id",id).order("created_at",{ascending:false}),
        qdb.from("quote_payment_links").select("*").eq("quote_request_id",id).order("created_at",{ascending:false}),
        qdb.from("quote_fulfilments").select("*").eq("quote_request_id",id).order("created_at",{ascending:false}),
        qdb.from("supplier_connections").select("id,name,query_channel").eq("active",true).order("priority")
      ]);
      for(const x of [q,r,o,m,e,p,f,suppliers]) if(x.error) throw x.error;
      return json({ok:true,quote:q.data,responses:r.data||[],offers:o.data||[],messages:m.data||[],events:e.data||[],payment_links:p.data||[],fulfilments:f.data||[],suppliers:suppliers.data||[]});
    }

    if(req.method==="POST"&&action==="record_supplier_response"){
      const id=String(b.quote_id||"");
      const {data:q,error:qe}=await qdb.from("quote_requests").select("id,supplier_id,quantity,status").eq("id",id).single();
      if(qe||!q) return json({ok:false,error:"Quote not found."},404);
      if(!["REQUESTED","SENT_TO_SUPPLIER","SUPPLIER_RESPONSE","OWNER_REVIEW","QUOTED_TO_CUSTOMER"].includes(q.status)) return json({ok:false,error:"Accepted or closed quotations cannot be revised."},409);
      const supplierId=String(b.supplier_id||q.supplier_id||"").trim();
      if(!supplierId) return json({ok:false,error:"Select the actual active supplier before recording a supplier response. Unmapped requests must not be routed automatically."},409);
      const {data:supplier,error:se}=await qdb.from("supplier_connections")
        .select("id,name").eq("id",supplierId).eq("active",true).maybeSingle();
      if(se) throw se;
      if(!supplier) return json({ok:false,error:"Selected supplier is not registered or active."},409);
      if(q.supplier_id!==supplier.id){
        const {error:ue}=await qdb.from("quote_requests")
          .update({supplier_id:supplier.id,updated_at:new Date().toISOString()}).eq("id",id);
        if(ue) throw ue;
      }
      const {data:r,error}=await qdb.from("supplier_quote_responses").insert({
        quote_request_id:id,supplier_id:supplier.id,supplier_reference:b.supplier_reference||null,
        supplier_cost:b.supplier_cost??null,stock_available:b.stock_available??null,
        availability_text:b.availability_text||null,lead_time_text:b.lead_time_text||null,
        estimated_dispatch:b.estimated_dispatch||null,packaging_cost:b.packaging_cost||0,
        freight_cost:b.freight_cost||0,vat_amount:b.vat_amount??null,vat_included:b.vat_included??null,
        moq:b.moq??null,warranty_text:b.warranty_text||null,returns_text:b.returns_text||null,
        quote_valid_until:b.quote_valid_until||null,raw_response:b.raw_response||{}
      }).select("*").single();
      if(error) throw error;
      const {error:statusError}=await qdb.from("quote_requests").update({status:"SUPPLIER_RESPONSE",updated_at:new Date().toISOString()}).eq("id",id);
      if(statusError) throw statusError;
      await event(id,"SUPPLIER_RESPONSE",{response_id:r.id,supplier_id:supplier.id,supplier_name:supplier.name},a.user.id);
      return json({ok:true,response:r,supplier});
    }

    if(req.method==="POST"&&action==="create_offer"){
      const id=String(b.quote_id||""), sr=String(b.supplier_response_id||"");
      const {data:q,error:qe}=await qdb.from("quote_requests").select("id,quantity,supplier_id").eq("id",id).single();
      if(qe||!q) return json({ok:false,error:"Quote not found."},404);
      if(!q.supplier_id) return json({ok:false,error:"Assign the actual supplier and record its response before creating a customer offer."},409);
      if(!sr) return json({ok:false,error:"A verified supplier response is required before creating a customer offer."},409);
      const {data:srRow,error:sre}=await qdb.from("supplier_quote_responses").select("id,supplier_id,stock_available,quote_valid_until")
        .eq("id",sr).eq("quote_request_id",id).maybeSingle();
      if(sre) throw sre;
      if(!srRow||srRow.supplier_id!==q.supplier_id) return json({ok:false,error:"The supplier response does not match the supplier assigned to this quote."},409);
      const fulfilmentMethod=b.fulfilment_method;
      const fulfilmentAddress=typeof b.fulfilment_address==="string"?b.fulfilment_address.trim():"";
      if(!["pickup","delivery"].includes(fulfilmentMethod)|| (fulfilmentMethod==="delivery"&&(!fulfilmentAddress||fulfilmentAddress.length>1000))) return json({ok:false,error:"Confirm collection or a delivery address before quoting."},400);
      let totals;
      try {totals=legacyOfferTotals({requestedQuantity:q.quantity,quantity:b.quantity,unitPrice:b.unit_selling_price,stockAvailable:srRow.stock_available,deliveryTotal:b.delivery_total??0,fulfilmentMethod,extraVat:b.vat_total??0,supplierValidUntil:srRow.quote_valid_until,expiresAt:undefined});}
      catch(e){return json({ok:false,error:(e as Error).message},400);}
      const {unit,merchandise,packaging:pack,delivery:freight,total,expiresAt}=totals,vat=0;
      const offerToken=crypto.randomUUID().replaceAll("-","")+crypto.randomUUID().replaceAll("-","");
      const {data:o,error}=await qdb.from("quote_customer_offers").insert({
        quote_request_id:id,supplier_response_id:sr||null,unit_selling_price:unit,
        merchandise_total:merchandise,packaging_total:pack,delivery_total:freight,vat_total:vat,
        grand_total:total,currency:"ZAR",payment_terms:b.payment_terms||null,
        customer_message:b.customer_message||null,approved_by:a.user.id,approved_at:new Date().toISOString(),
        expires_at:expiresAt,public_token:offerToken,fulfilment_method:fulfilmentMethod,fulfilment_address:fulfilmentMethod==='delivery'?fulfilmentAddress:null
      }).select("*").single();
      if(error) throw error;
      const {data:updatedQuote,error:updateError}=await qdb.from("quote_requests").update({status:"QUOTED_TO_CUSTOMER",updated_at:new Date().toISOString()}).eq("id",id).in("status",["REQUESTED","SENT_TO_SUPPLIER","SUPPLIER_RESPONSE","OWNER_REVIEW","QUOTED_TO_CUSTOMER"]).select("id").maybeSingle();
      if(updateError||!updatedQuote) return json({ok:false,error:"Quotation state changed. Owner review required."},409);
      await event(id,"OFFER_APPROVED",{offer_id:o.id,grand_total:total},a.user.id);
      const reviewPath="/quote-review.html#token="+encodeURIComponent(offerToken);
      let reviewUrl:string|null=null;
      try {const origin=new URL(Deno.env.get("PUBLIC_STOREFRONT_ORIGIN")||"");if(origin.protocol==="https:"&&!origin.username&&!origin.password&&origin.pathname==="/"&&!origin.search&&!origin.hash) reviewUrl=new URL(reviewPath,origin.origin).href;} catch {/* Store origin not configured yet. */}
      return json({ok:true,offer:o,public_token:o.public_token,quote_review_path:reviewPath,quote_review_url:reviewUrl});
    }

    if(req.method==="POST"&&action==="create_payment_link"){
      return json({ok:false,error:"No payment provider is connected yet. Connect an authorised payment provider before generating a live customer paylink."},503);
    }

    if(req.method==="POST"&&action==="record_payment"){
      const id=String(b.quote_id||""), status=String(b.payment_status||"PAID");
      if(status==="PAID") return json({ok:false,error:"Verified payment reconciliation is required; manual status changes do not establish cleared funds."},409);
      if(!["FAILED","EXPIRED","CANCELLED"].includes(status)) return json({ok:false,error:"Invalid payment status."},400);
      const {data:o,error:oe}=await qdb.from("quote_customer_offers").select("id,quote_request_id").eq("quote_request_id",id).order("created_at",{ascending:false}).limit(1).maybeSingle();
      if(oe) throw oe; if(!o) return json({ok:false,error:"Offer not found."},404);
      const {data:pl}=await qdb.from("quote_payment_links").select("id").eq("offer_id",o.id).order("created_at",{ascending:false}).limit(1).maybeSingle();
      if(pl?.id){const {error:paymentError}=await qdb.from("quote_payment_links").update({status,paid_at:null,updated_at:new Date().toISOString()}).eq("id",pl.id).neq("status","PAID");if(paymentError)throw paymentError;}
      await event(id,"PAYMENT_"+status,{offer_id:o.id,payment_reference:b.payment_reference||null},a.user.id);
      return json({ok:true,payment_status:status});
    }

    if(req.method==="POST"&&action==="authorize_procurement"){
      const id=String(b.quote_id||"");
      const {data:q,error:qe}=await qdb.from("quote_requests").select("id,status,supplier_id").eq("id",id).single();
      if(qe||!q) return json({ok:false,error:"Quote not found."},404);
      if(q.status!=="PAID") return json({ok:false,error:"Procurement authorization requires confirmed customer payment."},409);
      // A legacy status alone is not proof of cleared funds. The provider-backed reconciliation integration is not yet enabled.
      const paymentReconciliationReady=false;
      if(!paymentReconciliationReady) return json({ok:false,error:"Verified payment reconciliation is not yet enabled; procurement remains blocked."},409);
      if(!q.supplier_id) return json({ok:false,error:"Procurement cannot be authorized until an actual supplier is assigned."},409);
      const {data:activeSupplier,error:ase}=await qdb.from("supplier_connections").select("id")
        .eq("id",q.supplier_id).eq("active",true).maybeSingle();
      if(ase) throw ase;
      if(!activeSupplier) return json({ok:false,error:"Assigned supplier is not active. Procurement authorization blocked."},409);
      const {data:o}=await qdb.from("quote_customer_offers").select("id,supplier_response_id").eq("quote_request_id",id).order("created_at",{ascending:false}).limit(1).maybeSingle();
      if(!o) return json({ok:false,error:"Customer offer not found."},404);
      if(!o.supplier_response_id) return json({ok:false,error:"Customer offer has no supplier response. Procurement authorization blocked."},409);
      const {data:sr,error:sre}=await qdb.from("supplier_quote_responses").select("id,supplier_id")
        .eq("id",o.supplier_response_id).eq("quote_request_id",id).maybeSingle();
      if(sre) throw sre;
      if(!sr||sr.supplier_id!==q.supplier_id) return json({ok:false,error:"Offer supplier response does not match the assigned supplier. Procurement authorization blocked."},409);
      const {data:po,error}=await qdb.from("supplier_procurement_orders").insert({
        quote_request_id:id,supplier_id:q.supplier_id,offer_id:o.id,supplier_order_reference:b.supplier_order_ref||null,
        supplier_order_status:"AUTHORIZED",authorized_by:a.user.id,authorized_at:new Date().toISOString(),
        notes:b.notes||null
      }).select("*").single();
      if(error) throw error;
      await qdb.from("quote_requests").update({status:"SUPPLIER_ORDERED",updated_at:new Date().toISOString()}).eq("id",id);
      await event(id,"PROCUREMENT_AUTHORIZED",{procurement_order_id:po.id,supplier_order_ref:b.supplier_order_ref||null},a.user.id);
      return json({ok:true,procurement_order:po});
    }

    if(req.method==="POST"&&action==="delivery_update"){
      // No dispatch or collection mutation before a trusted reconciliation/release adapter is installed.
      const fulfilmentReconciliationReady=false;
      if(!fulfilmentReconciliationReady) return json({ok:false,error:"Verified fulfilment reconciliation is not yet enabled."},409);
      const id=String(b.quote_id||""), method=String(b.delivery_method||"");
      const allowed=["COURIER","PAXI","LOCKER","COLLECTION","OTHER"]; if(!allowed.includes(method)) return json({ok:false,error:"Invalid delivery method."},400);
      const {data:q,error}=await qdb.from("quote_requests").select("id").eq("id",id).single(); if(error||!q) return json({ok:false,error:"Quote not found."},404);
      const {data:f,error:fe}=await qdb.from("quote_fulfilments").insert({
        quote_request_id:id,method,provider:b.provider||null,tracking_reference:b.tracking_ref||null,
        collection_point:b.collection_point||null,delivery_address:b.delivery_address||null,status:b.status||"BOOKING_PENDING",notes:b.notes||null
      }).select("*").single(); if(fe) throw fe;
      await event(id,"DELIVERY_UPDATED",{fulfilment_id:f.id,method,tracking_ref:b.tracking_ref||null},a.user.id);
      return json({ok:true,fulfilment:f});
    }

    if(req.method==="POST"&&action==="status"){
      const id=String(b.quote_id||""), status=String(b.status||"");
      const allowed=["SENT_TO_SUPPLIER","OWNER_REVIEW","EXPIRED","DECLINED","CANCELLED"];
      if(!allowed.includes(status)) return json({ok:false,error:"Invalid quote status."},400);
      if(status==="SUPPLIER_ORDERED") return json({ok:false,error:"Use authorize_procurement after payment confirmation."},409);
      const {data,error}=await qdb.from("quote_requests").update({status,updated_at:new Date().toISOString()}).eq("id",id).in("status",["REQUESTED","SENT_TO_SUPPLIER","SUPPLIER_RESPONSE","OWNER_REVIEW","QUOTED_TO_CUSTOMER"]).select("*").maybeSingle();
      if(!error&&!data) return json({ok:false,error:"Accepted or closed quotations require a dedicated resolution workflow."},409);
      if(error) throw error; await event(id,status,{},a.user.id); return json({ok:true,quote:data});
    }

    return json({ok:false,error:"Unknown action."},400);
  }catch(e){return json({ok:false,error:String((e as Error)?.message||e)},500);}
});