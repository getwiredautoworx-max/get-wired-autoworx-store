import { handleRequest } from "./index.ts";
import { cartCanonical, destinationCanonical, digest, signQuote } from "../_shared/delivery-quote.ts";

Deno.test("checkout handler rejects forged or altered delivery quotes before RPC and accepts a valid bound quote", async () => {
  const secret = "checkout-test-secret-with-more-than-32-characters";
  const savedEnv = new Map<string, string | undefined>();
  for (const key of ["SUPABASE_URL", "SUPABASE_SERVICE_ROLE_KEY", "SUPABASE_SECRET_KEYS", "DELIVERY_QUOTE_SIGNING_SECRET", "SUPABASE_PUBLISHABLE_KEY", "DIRECT_EFT_BANK_NAME", "DIRECT_EFT_ACCOUNT_NAME", "DIRECT_EFT_ACCOUNT_NUMBER", "DIRECT_EFT_BRANCH_CODE", "DIRECT_EFT_ACCOUNT_TYPE"]) savedEnv.set(key, Deno.env.get(key));
  const originalFetch = globalThis.fetch;
  let rpcCalls = 0;
  const product = {
    public_sku: "GW-12345678", active: true, specifications: { price_status: "VERIFIED" },
    price: 155.25, cost_price: 100, weight_kg: 2, length_cm: 10, width_cm: 10, height_cm: 5,
  };
  globalThis.fetch = (async (input: RequestInfo | URL, _init?: RequestInit) => {
    const url = String(input);
    if (url.includes("/auth/v1/user")) return new Response(JSON.stringify({ id: "00000000-0000-4000-8000-000000000001", email: "checkout@example.com", email_confirmed_at: new Date().toISOString() }), { status: 200, headers: { "Content-Type": "application/json" } });
    if (url.includes("/rest/v1/products")) return new Response(JSON.stringify([product]), { status: 200, headers: { "Content-Type": "application/json" } });
    if (url.includes("/rest/v1/rpc/create_store_order_v3")) {
      rpcCalls++;
      const requestBody = JSON.parse(String(_init?.body || "{}"));
      if (requestBody.p_policy_version !== "GW-TERMS-RETURNS-2026-12-10-165770c3-4dbe5daf" || requestBody.p_customer_user_id !== "00000000-0000-4000-8000-000000000001" || requestBody.p_order_payload?.p_terms_accepted !== true || requestBody.p_order_payload?.p_returns_accepted !== true || requestBody.p_order_payload?.p_policy_version !== 'GW-TERMS-RETURNS-2026-12-10-165770c3-4dbe5daf') throw new Error("Durable policy audit arguments were not passed to the atomic order RPC");
      if (JSON.stringify(requestBody.p_order_payload.p_items) !== JSON.stringify([{public_sku:"GW-12345678",quantity:2}])) throw new Error("Non-canonical or browser-controlled cart reached the order RPC");
      return new Response(JSON.stringify({ order_id: "test-order", order_number: 1001, subtotal: 310.5, packaging_fee: 70, delivery_fee: 85.5, total: 466, payment_status: "pending", policy_version: "GW-TERMS-RETURNS-2026-12-10-165770c3-4dbe5daf", policy_acknowledged_at: "2026-10-30T10:00:00Z" }), { status: 200, headers: { "Content-Type": "application/json" } });
    }
    throw new Error("Unexpected fetch in isolated checkout test: " + url);
  }) as typeof fetch;

  try {
    Deno.env.set("SUPABASE_URL", "https://supabase.test");
    Deno.env.set("SUPABASE_SERVICE_ROLE_KEY", "test-service-role-key");
    Deno.env.delete("SUPABASE_SECRET_KEYS");
    Deno.env.set("DELIVERY_QUOTE_SIGNING_SECRET", secret);
    Deno.env.set("SUPABASE_PUBLISHABLE_KEY", "test-publishable-key");
    Deno.env.set("DIRECT_EFT_BANK_NAME", "Test Bank");
    Deno.env.set("DIRECT_EFT_ACCOUNT_NAME", "Get Wired AutoWorx");
    Deno.env.set("DIRECT_EFT_ACCOUNT_NUMBER", "0000000000");
    Deno.env.set("DIRECT_EFT_BRANCH_CODE", "000000");
    Deno.env.set("DIRECT_EFT_ACCOUNT_TYPE", "Business Cheque");
    const items = [{ public_sku: "GW-12345678", quantity: 2 }];
    const destination = { p_delivery_address: "1 Main St", p_city: "Durban", p_province: "KwaZulu-Natal", p_postal_code: "4001" };
    const parcel = { weight_kg: 4, length_cm: 10, width_cm: 10, height_cm: 5 };
    const now = Date.now();
    const claims = {
      v: 1, cart_hash: await digest(cartCanonical(items)), destination_hash: await digest(destinationCanonical(destination)),
      provider: "The Courier Guy", service: "Standard", price: 85.5, currency: "ZAR", parcel,
      issued_at: now, expires_at: now + 600000, nonce: "integration-nonce",
    };
    const token = await signQuote(claims, secret);
    const quote = { live: true, provider: claims.provider, service: claims.service, price: claims.price, currency: claims.currency, nonce: claims.nonce, quote_token: token };
    const base = {
      p_customer_name: "Checkout Test", p_customer_email: "checkout@example.com", p_customer_phone: "0744884234",
      ...destination, p_delivery_fee: 85.5, p_payment_method: "direct_eft", p_notes: "integration test",
      p_items: items, p_delivery_method: "delivery", p_delivery_quote: quote, p_terms_accepted: true, p_returns_accepted: true, p_policy_version: 'GW-TERMS-RETURNS-2026-12-10-165770c3-4dbe5daf',
    };
    async function submit(payload: Record<string, unknown>) {
      return await handleRequest(new Request("https://edge.test/store-checkout", { method: "POST", headers: { "content-type": "application/json", "Authorization": "Bearer test-access-token" }, body: JSON.stringify(payload) }));
    }

    const unaccepted = await submit({ ...base, p_terms_accepted: false });
    if (unaccepted.status !== 400 || rpcCalls !== 0) throw new Error("Checkout accepted missing policy acknowledgement");

    for (const patch of [{p_returns_accepted:false},{p_returns_accepted:undefined},{p_returns_accepted:"true"},{p_policy_version:"old"}]) {
      const invalid = await submit({...base,...patch});
      if(invalid.status!==400 || rpcCalls!==0) throw new Error("Invalid policy acknowledgement reached RPC");
    }
    const forged = await submit({ ...base, p_delivery_quote: { live: true, provider: "The Courier Guy", service: "Standard", price: 85.5, currency: "ZAR" } });
    if (forged.status !== 409 || rpcCalls !== 0) throw new Error("Forged live=true quote reached order RPC");

    const [tokenPayload, tokenSignature] = token.split(".");
    const badToken = tokenPayload + "." + (tokenSignature.startsWith("A") ? "B" : "A") + tokenSignature.slice(1);
    const tampered = await submit({ ...base, p_delivery_quote: { ...quote, quote_token: badToken } });
    if (tampered.status !== 400 || rpcCalls !== 0) throw new Error("Tampered quote token reached order RPC");

    const changedAddress = await submit({ ...base, p_delivery_address: "2 Main St" });
    if (changedAddress.status !== 400 || rpcCalls !== 0) throw new Error("Quote token was accepted for a different address");

    const changedCart = await submit({ ...base, p_items: [{ public_sku: "GW-12345678", quantity: 3 }] });
    if (changedCart.status !== 400 || rpcCalls !== 0) throw new Error("Quote token was accepted for a changed cart");

    const changedFee = await submit({ ...base, p_delivery_fee: 90 });
    if (changedFee.status !== 400 || rpcCalls !== 0) throw new Error("Changed delivery fee reached order RPC");

    const overflow = await submit({ ...base, p_delivery_method: "pickup", p_delivery_fee: 0, p_delivery_quote: null, p_items: [{public_sku:"GW-12345678",quantity:60},{public_sku:"GW-12345678",quantity:40}] });
    if (overflow.status !== 400 || rpcCalls !== 0) throw new Error("Duplicate SKU bypassed quantity cap at pickup");
    const valid = await submit(base);
    if (valid.status !== 200 || Number(rpcCalls) !== 1) throw new Error("Valid bound quote did not reach mocked order RPC");
    const result = await valid.json();
    if (result.order_number !== 1001) throw new Error("Valid checkout response was not returned");
    if (result.payment_instructions?.bank_name !== "Test Bank" || result.payment_instructions?.payment_reference !== "GW-1001") throw new Error("Complete Direct EFT instructions were not returned with the order reference");

    Deno.env.delete("DIRECT_EFT_BRANCH_CODE");
    const incompleteBankConfig = await submit({ ...base, p_items: [{public_sku:"GW-12345678",quantity:1,price:1},{public_sku:"GW-12345678",quantity:1,price:1}] });
    const incompleteResult = await incompleteBankConfig.json();
    if (incompleteBankConfig.status !== 200 || incompleteResult.payment_instructions) throw new Error("Partial Direct EFT bank configuration must not be exposed");
  } finally {
    globalThis.fetch = originalFetch;
    for (const [key, value] of savedEnv) {
      if (value === undefined) Deno.env.delete(key); else Deno.env.set(key, value);
    }
  }
});
