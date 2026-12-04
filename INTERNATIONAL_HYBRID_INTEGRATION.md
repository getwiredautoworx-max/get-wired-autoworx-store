# International hybrid-commerce integration blueprint
Date: 2026-12-04. Owner instruction: study all nine benchmarks and seamlessly adapt their best practices into the existing Get Wired AutoWorx store. No platform migration, paid subscriptions or production deployment authorised.

## Evidence and application
- GTO Parts: separate quote basket and additional information collection; adapt to one visible basket with internal confirmed/pending groups. https://www.gtopartsshop.com/Policies/About-Our-Quote-Service (indexed source; direct retrieval unavailable).
- RS Australia: basket-to-quote, PDF/email, quote redemption; adapt quote request and account history. https://au.rs-online.com/web/content/support/all-articles/quotes
- DigiKey: myLists, substitutes, lead times, quote price lock and selected item cart conversion; adapt saved lists and partial acceptance; do not copy 30-day validity because supplier confirmation may expire sooner. https://www.digikey.com/en/help-support/place-an-order/request-quote-online ; https://www.digikey.com/en/blog/a-seamless-way-to-lock-in-your-quotes-for-30-days-with-digi-keys-mylists
- Sourcengine: single/multiple parts RFQ and sourced checkout basket. https://www.sourcengine.com/rfq-marketing (indexed source; direct retrieval unavailable).
- NUT International: part number, brand, quantity and destination sourcing intake. https://nut-global.com/how-we-work/ (indexed source; direct retrieval unavailable).
- Adobe Commerce B2B: owner line-level revisions, shipping changes, quote comments/history, notifications and acceptance. https://experienceleague.adobe.com/en/docs/commerce-admin/b2b/quotes/quote-price-negotiation ; https://experienceleague.adobe.com/en/docs/commerce-admin/b2b/quotes/account-dashboard-my-quotes
- Crutchfield: verified vehicle-specific fitment and installation accessories. https://www.crutchfield.com/learn/learningcenter/car/car_stereo/glossary.html (indexed source; direct retrieval unavailable).
- Apple: designated collector, photo ID, order reference, ready notification. https://www.apple.com/legal/sales-support/sales-policies/retail/
- Best Buy: designated pickup contact, ID and arrival check-in. https://www.bestbuy.com/site/help-topics/curbside-pickup-faqs/pcmcat1568729727545.c?id=pcmcat1568729727545%2F (indexed source). Adopt appointment-only secure collection, not unrestricted curbside release.

## Integration contract
Reuse existing storefront routes, product catalogue, customer auth, owner admin.html, supplier-quote and store-checkout functions, delivery quote security and existing database. Current isolated hybrid-quote.mjs and secure-collection.mjs are building blocks, not operational integrations. Read actual code and run existing tests before wiring. Do not create duplicate apps, customer accounts, cart stores or independent sources of pricing truth. Keep supplier costs and identities private.

### Release A: trading-critical (P05/P06/P07/P09/P10/P13)
1. Unified catalogue cards and basket: explicitly show confirmed price/quantity versus confirmation required, without asserting inventory from stale catalogue snapshots. Search by brand/model/part number. Existing navigation remains intact. Persist basket on sign-in and do not silently lose pending lines.
2. Basket checkout: confirmed-only or whole-basket quotation; server classifies based on current verified stock and selling price. Preserve pending items when confirmed items purchased. One customer-visible quote reference and consolidated owner request; separate internal supplier tasks per line. Support pending/unavailable/confirmed lines and stock validity.
3. Owner quote inbox: priority and age, supplier routing, response capture, private cost/approved supplier-specific pricing, alternatives, immutable versions, expiry default 24h capped by supplier validity. Send revision notice through permitted configured channels; durable idempotent notification outbox with retry/failure record; preview uses mock delivery. No real customer notifications in preview.
4. Customer My Quotes: original versus revised prices, available quantity and lead time, select/reduce/remove lines, decline or request reconfirmation; explicit acceptance of exact server totals. Quote-to-order atomic idempotent conversion; preserve other pending items. R35 packaging per unit, free collection, bound delivery requote if selection changes. No expired/superseded quote payment, no invented stock or shipping fees.
5. Unified owner order queue: accepted/payment pending, verified paid, preparation, dispatch/collection, completed. Customer sees appropriate statuses only; no private supplier or cost data. Secure collection under master section 11: verified payment, nominated collector, appointment, identity, one-use PIN, atomic release/attempt tracking and audit. Ready and arrival notifications must not reveal stock locations or override owner approval.

### Release B: useful conversion improvements (P05/P08/P10; parallel if safe)
6. My Vehicle: year/make/model/variant/engine only as required; saved garage optional. Match verified compatibility; distinguish fits, does not fit, unverified. Do not infer from superficial similarity. Show confirmed required harnesses, fascia, aerial adapters and installation accessories; optional installation quote, sales-first positioning.
7. Special-order sourcing: compact request in search-no-results and product pages; part number/model, vehicle, quantity, optional image, contact/fulfilment. Owner routes to suppliers and returns same quotation workflow. Validate uploads; no automatic image-based fitment claims. No public supplier details.
8. Saved product lists, quote history, repeat basket with fresh verification, customer-initiated PDF/download where safe. Avoid unsolicited reminders; use consent-aware communication and limited expiry reminders.
9. Owner dashboard: one control centre with counts and actions for requests, supplier response, customer acceptance, payments, preparation, dispatch, collection and catalogue intake. Counts from authoritative records, not hard-coded sample figures. Basic funnel metrics: quote response time, acceptance rate, checkout abandonment, fulfilment delays, fitment returns. No fake analytics.

### Release C: deferred (P15)
Trade accounts, bulk Excel customer ordering, reusable trade quote templates and supplier synchronisation only after initial trading gates. Do not postpone launch for these.

## Acceptance
Isolated end-to-end scenarios: confirmed-only purchase, mixed basket quote, partial purchase, multiple suppliers, unavailable and substitute lines, price increases/decreases, quantity changes, expired/superseded revisions, tampered totals, duplicate requests/notifications/payments, unauthorised access, pickup vs delivery, collection replay/concurrency, fitment unknown, special-order request, mobile navigation. Verify exact deployed preview SHA and public payload privacy. Production, live migrations, actual messages/payments and merchant activation remain gated by prior owner rules.

## Current checkpoint
Research and blueprint only; no new customer-facing functionality or deployment claimed. GTO, Sourcengine, NUT, Crutchfield and Best Buy direct pages could not all be opened in research; evidence limited to indexed official-source excerpts. RS, DigiKey, Adobe and Apple opened directly. Existing code paths checked in main root; integration remains to be executed and verified.
