# Production readiness — 10 December 2026

Status: **HOLD — no deployment or live payment activation until full audit and owner approval.**

## Implementation baseline
- Main commits fce680fb0623165c92c2bace6fa9bafe9282732d, a48e0101b34bdb6d4b37be88da1b2a51ba41bf58, ffc585791daf16deba1e12ab1ec95f0e929c9c99, 712521bb8267a32c5b77d5fd4cd38b4784228131 contain checkout policy, quotation review, seven-day pricing, free collection, owner syntax and public packaging fixes.
- Current policy versions: Terms blob 165770c349a7103154edc8f77f9d0a3c1ab84281; Returns blob 4dbe5daf591a01a61a692b2c787edf3f7c2b587b. Version GW-TERMS-RETURNS-2026-12-10-165770c3-4dbe5daf. Recompute/version policies and retest when material changes are made.
- Keep customer browsing unrestricted. Quote review shows prices, fulfilment, both acknowledgements and material conditions before commitment.
- Direct calculation checks: three R499.99 items collected R1499.97 total, delivered with R85.50 courier R1690.47 total; seven-day expiry, seven invalid quotation inputs rejected. Hybrid two R999 items: pickup R1998.00, delivery with R85 courier R2153.00. Checkout, quote review and owner HTML scripts compile in JavaScript parser. These are not complete runtime or browser tests.
- Owner payment, procurement and fulfilment controls remain fail-closed until trusted reconciliation/release is wired. Do not allow a payment screenshot, manual status update, arbitrary payment URL or unauthenticated request to release goods.

## Catalogue reconciliation (read-only)
- Approved ASC revision 2 manifest: releases/asc-revision2/public-manifest.json, Git blob e075e329529cc509dd9e21254ce768d19d04393b.
- 354 unique public SKUs: 77 aerials, 155 globes, 122 fuel pumps. All 354 referenced image paths exist in main's Git tree. This is a path check, not a byte/image quality check.
- All 354 manifest SKUs match Supabase rows; zero wrong category or wrong QUOTE_REQUIRED status; zero active or positive-price rows. Do not activate before the audit. No database write performed.
- Main's local catalogue preview arrays are empty; the existing approved-storefront-preview-trigger branch at 2c6ef36f3b62411969ae26b8756d035b4db0f9b2 contains separate audio data. Previous 2,758-product preview baseline is not evidence of current main/production readiness. Reconcile all approved ASC and audio records and image hashes; exclude withheld/unapproved items and supplier cost/confidential data. Do not blindly merge the older branch or reactivate obsolete records.

## Audit gates (must pass before deployment)
1. Freeze one exact release commit; reconcile full catalogue against approved manifests, latest owner approvals and private supplier mappings; compare SKU/category/image/price counts; verify actual customer-visible catalogue and search.
2. Execute database migration tests in an isolated PostgreSQL environment. Review live schema drift, grants/RLS, policy version snapshots, quote expiry, stale/duplicate acceptance, race conditions, totals, idempotency and supplier routing. Run existing Deno/Node and browser regression suites, including checkout and owner login.
3. Confirm authorized payment provider account and secure configuration (Payfast/Peach or approved alternative); test callback signature, amount/reference/currency matching, replay and reversal. No provider is presumed approved. Verify secure collection PIN/appointment, staff authorization, identity checks and one-time release with existing candidate code; connect trusted adapters only after testing.
4. Validate customer-visible legal disclosures (CPA/ECTA, applicable MIOSA requirements, business address and identity) and supplier-specific warranty terms. Verify two acknowledgements are persisted before payment and no surprise fees.
5. Build customer-only package from frozen commit; include quote-review.html, no private sources, no supplier costs, no review-only products represented as confirmed stock. Non-production preview must be inspected on mobile and desktop, including complete quotation-to-payment-to-fulfilment test with sandbox fixtures.
6. Obtain owner approval, then coordinate migration/edge/frontend rollout and rollback, Axxess replacement and live verification. Never consume paid credits without authorization.

Pending: full catalogue and price reconciliation, multi-item hybrid quote integration, payment provider configuration and reconciliation integration, secure collection wiring, isolated migration/edge/browser tests, hosted preview and owner approval. No live deployment, database update or paid workflow run authorized by this record.
