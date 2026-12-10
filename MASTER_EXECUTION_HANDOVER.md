# GET WIRED AUTOWORX — MASTER EXECUTION HANDOVER
**Effective: 4 December 2026 | Mandatory session-start instructions | Owner-directed recovery plan**

## 1. Conclusion and purpose
The GitHub project was created on 15 September 2026. By 4 December 2026 (80 elapsed days), a stocked non-production preview existed, but no accepted, fully operational trading store had been delivered. Execution has been inefficient: repeated audits and reports, unfinished corrections, unauthorised layout replacement and excessive dependence on the owner's repeated prompts. The owner has already supplied standing authorisation for routine development and non-production testing. The recovery objective is to finish the existing store, not start again. Measure success by verified deliverables and readiness to trade, not volume of activity or reports.

## 2. Mandatory operating contract
Read this file FIRST before every project session, followed by HANDOVER_CURRENT.md (latest entries), AI_HANDOVER_OWNER_DIRECTIVES_2026-11-05.md (only where consistent with newer owner decisions), and any exact files needed for the next task. Latest explicit owner instruction overrides historical conflicts. This file is the current operational queue; the older automation/task-queue.json contains superseded empty-store and pricing restrictions and must not be executed blindly.

- Execute: identify → implement → test → fix failures → deploy authorised preview → verify actual hosted result → record evidence → close → next task. Do not terminate at discovery or planning when an implementation can proceed.
- Use available tools in the same session. Start independent workstreams in parallel where safe; coordinate shared-file edits and deployments. While a deployment runs, advance unrelated authorised work. Do not wait for the owner to say continue.
- A session may stop only when the authorised work is completed, an actual access/resource/approval blocker prevents further progress, or the execution environment genuinely ends the session. Record the exact next executable action and any outstanding independent work, not a vague promise. Do not fabricate background activity.
- Give concise factual reports of completed changes, verified results, exact blockers and necessary owner decisions. No lectures, repetitive apologies, redundant task lists or invented ETAs. Progress updates must not replace implementation.
- Keep one canonical project and one coordinated preview candidate. Reuse verified work, avoid unnecessary branches/rebuilds, and never replace an approved architecture to solve a cosmetic issue.
- Never mark a task closed on intention, a commit alone, a queued run, or an untested build. Evidence must match the relevant acceptance criteria; distinguish implementation, tests, deployment, browser verification and owner acceptance.
- Do not reopen a completed task without new evidence, a regression or an explicit changed requirement. Preserve history and scope exclusions.
- If a test fails, inspect the failure and correct it. Avoid blind retries; document actual error and precise dependency when blocked. Proceed with other independent tasks.
- Owner intervention only for genuinely required business decisions, access, new costs, release approval or essential missing evidence that cannot be sourced independently. No production mutation, payment activation, live order submission, credential exposure or unauthorised expenditure.
- Update this master queue after each substantive result. Record task ID, state, commit, run/test evidence, hosted URL, exceptions and next action. Keep historic detail in HANDOVER_CURRENT.md; keep this file concise and current.

## 3. Mistakes that must not recur
1. Repeatedly identifying issues without implementing corrections.
2. Stopping after tool discovery or a progress report.
3. Requiring repeated owner prompts to continue already-authorised work.
4. Leaving independent tasks idle while another task or deployment runs.
5. Repeating audits and reopening completed work without new evidence.
6. Replacing the approved multi-page layout with a simplified catalogue.
7. Settling for a generic, visually weak storefront or broken/fabricated brand logos.
8. Confusing build success with actual customer-facing visual and functional verification.
9. Claiming completion, deployment or background work without evidence.
10. Creating unnecessary branches, duplicated projects or unapproved hosting costs.
11. Ignoring supplier-specific pricing, scope, source privacy or production holds.
12. Giving apologies, explanations and recommendations in place of implemented results.

## 4. Immutable working constraints (unless owner explicitly changes them)
- Repository: getwiredautoworx-max/get-wired-autoworx-store; canonical main. Existing preview branch: approved-storefront-preview-trigger. Cloudflare preview: https://approved-storefront-preview.get-wired-autoworx-store.pages.dev/ . Production domain: getwiredauto.co.za; production HOLD until explicit owner approval.
- No Netlify/Replit or unauthorised Cloudflare/GitHub Actions credits, paid runners or new hosting provider. Use the existing authorised non-production deployment mechanism. Preserve Supabase and Axxess infrastructure; no live writes, payment or DNS changes without approval.
- Preserve established three-category storefront hierarchy and department → brand → product type → product detail navigation. Improve only the visual shell and usability where appropriate. Marketplace-quality desktop/mobile search, navigation, cards, branding and performance. Owner has rejected the latest shell as generic and boring.
- Only show relevant active-stock navigation in current preview; preserve underlying architecture for future expansion. Use official authentic logos, local assets, correct aspect ratio and consistent sizing. Harness & Trims is a category identity unless independently verified as a standalone brand; verify ONE/OneNav/OneX branding without conflating models.
- Planetworld: retain the 619 reconciled review products. Original supplier VAT-inclusive RRP unchanged at R1,000 or less; discount 5% strictly above R1,000; no extra VAT or markup. Seven withheld from 626 reviewed records (two missing RRP, five below cost-floor pending resolution); prior photo/scope exclusions remain outside current release, not blockers to confirmed subset. Do not silently change price rules or revive excluded records.
- Audio Connections: preserve and verify existing source and approved prices; do not apply Planetworld's discount automatically. ASC excluded; Electrocity Converters deferred until owner reuploads/authorises. No new supplier expansion before initial trading scope is ready.
- R35 packaging per item; delivery per verified courier quote (Courier Guy/PAXI); collection free. Fitment advice available. No invented stock quantities, compatibility, technical details, prices or courier fees.
- Branding: Get Wired AutoWorx, 074 4884 234, 29 Wattlebrook Crescent, Brookdale, Phoenix, Durban; 4.7★ Google Rating; product-specific warranty; installation services available; nationwide delivery. Do not expose supplier/internal procurement data in customer payloads.

## 5. Verified baseline — preserve completed work
Status as of 4 December 2026, based on GitHub checks for this handover:
| ID | Completed milestone (bounded claim) | Evidence |
|---|---|---|
| C01 | Technical data validation for original 693 Planetworld source records | Run 46239202165, job 141271948935; image exceptions separate |
| C02 | Confirmed catalogue review artifact (626 records before current RRP exclusions) | Run 46920824812; artifact 15627252283; expires 9 Dec 2026 |
| C03 | RRP build and 619-product candidate; 464 discounted, 155 unchanged | Run 47283792215; job 144875458839; build and hosted checks passed |
| C04 | Original multi-page layout restoration and current shared shell deployment | Commit f2686c075a2a11e6b7267bfae41eaef8c9b0cd60; run 47292738083; job 144904801927; build, deploy and hosted catalogue verification passed |
| C05 | Mandatory execution standards added and old handover preserved | Main commit d7d1e4d3cf684fb0746f31e83354368e2c650ceb |
The C04 shell is **NOT owner accepted**: the owner reports a generic design and incorrect/missing logos. Browser-level visual acceptance, every brand, search/navigation, image availability and purchasing functionality remain open. No independent claim of live production readiness. Main does not yet contain the stocked preview integration; preview-only deployment is not a production merge.

## 6. Current execution queue — smallest commercially viable store first
States: OPEN / IN_PROGRESS (actual execution only) / BLOCKED (specific evidence) / VERIFIED / OWNER_ACCEPTANCE / CLOSED / DEFERRED. All below are OPEN unless marked. No active job is implied by this list.

| ID | Workstream and immediate next action | Completion gate |
|---|---|---|
| P01 | Brand logos: obtain official assets for all active brand identities, starting with DrArtex, Focal, Kenwood, JVC. Audit Alpine, Amplified, Audison, Hertz, Kicker, ONE and Pioneer plus Harness & Trims category identity. Replace broken external mappings with local verified files on both brand tile and brand pages. | All active identities authentic and correctly rendered at desktop/mobile; no invented wordmarks; exact asset provenance; preview verified. |
| P02 | Premium shell: improve existing header, search, navigation, hero/category presentation, product cards, spacing and mobile layout; use existing draft-approved direction, not a new architecture. | Original routes and category hierarchy preserved; working desktop/mobile browser tests and visual review; owner accepts design. |
| P03 | Reusable preview pipeline: preserve pinned catalogue and price validation; eliminate dependency on expiring artifact by durable safe review package/reproducible builder; verify public payload allowlist and no supplier leakage. | Exact commit, 619 products and approved prices; reproducible build; all relevant hosted pages, assets and hashes verified. |
| P04 | Audio Connections: inspect existing source and staged assets, reconcile models, prices, images and technical data; integrate approved subset without disturbing Planetworld. | Source-to-listing counts, price/image checks, exclusions documented, customer preview verified. |
| P05 | Shopping UX: verify and repair search by model/product/brand, category/brand/product-type routes, filters, sorting, product details and mobile usability. | Automated route and representative customer browsing tests pass; no dead ends or hidden confirmed products. |
| P06 | Implement owner-approved hybrid checkout and versioned quotation workflow (§10), including mixed basket, partial acceptance, notifications and secure revised checkout. Extend existing implementation. | Isolated end-to-end quote, acceptance, direct checkout and mock order tests; no live writes or payment. |
| P07 | Packaging/delivery: R35 per item, free collection, actual courier quote integration or clear pending-quote flow. | Correct totals and delivery choice tests; no invented fees; secure handling of quote errors. |
| P08 | Fitment: verify model/application search and advice request flow using known data; no unsupported compatibility claims. | Accurate representative lookup and safe advice path; sandbox tests. |
| P09 | Security/privacy/performance: verify public package exclusions, database/access boundaries and checkout security; optimise image loads/caching and responsive browsing. | Evidence-based security checks, no leaked internal data, desktop/mobile performance and regression results. |
| P10 | Owner admin: verify existing mobile-friendly product/price/order management in isolated environment. | Core admin workflow and access checks pass; no live mutation. |
| P11 | Catalogue management: reuse existing dashboard and intake pipeline for Excel + images, validation, duplicate detection, category mapping, supplier-specific pricing and preview approval. | Demonstrate repeatable validated import on approved catalogue without production changes. Core trading work must not wait for advanced automation. |
| P12 | Consolidate integration into canonical project; reconcile stale branches/files/workflows selectively, not wholesale. | Current-main candidate tested, no regressions or lost source; one maintained deployment path; no production release. |
| P13 | Payment preparation: test mock checkout and supported payment provider integration using existing approved configuration; identify essential merchant/banking dependencies. | Secure test transactions, callback/reference checks; actual activation requires owner authorisation and required merchant access. |
| P14 | Final trading acceptance and launch — **OWNER APPROVAL REQUIRED** for production. | All critical gates verified, actual end-to-end sandbox order, owner-approved preview, production release plan and rollback; explicit approval before live deployment. |
| P15 | Additional catalogues, advanced automation, dedicated Android app — DEFERRED expansion. | Reopen in priority order after initial trading store readiness and specific supplier authorisation. |

### Scheduling
P01–P03 coordinate changes to preview assets; avoid overlapping deployment writes. P04, P06–P08, P09–P11 may advance independently in safe isolated scopes; P05 follows available UI and can test existing routes now. P12 integrates verified changes; P13 preparation can run in parallel but live activation stays gated. Prioritise P01/P02/P03 and P04–P09 for the first revenue-capable store. Do not make P11/P15 a prerequisite for initial launch.

## 7. Session checkpoint format
Date / task IDs / exact starting head / actual changes / test evidence / deployment evidence / state changes / precise remaining blocker or next executable step. If no actual change, state why. Do not recycle old reports as new progress. Historical reports remain evidence, not a substitute for current implementation.

**First executable step after this handover:** source and commit authentic local logo assets, fix both route mappings, test the actual brand tiles, then trigger the existing preview deployment. In parallel, inspect and implement the next safe independent checkout or Audio Connections correction. Do not seek another routine instruction.

## 8. Evidence links
- [Canonical repository](https://github.com/getwiredautoworx-max/get-wired-autoworx-store)
- [Latest verified preview deployment run](https://github.com/getwiredautoworx-max/get-wired-autoworx-store/actions/runs/47292738083)
- [Current preview](https://approved-storefront-preview.get-wired-autoworx-store.pages.dev/)
- [Historical handover](HANDOVER_CURRENT.md)
- [Owner directives](AI_HANDOVER_OWNER_DIRECTIVES_2026-11-05.md)

## 9. Checkpoint — handover creation
4 Dec 2026: owner requested binding conclusions, lessons, goals, current completed work and execution queue. Verified latest main d7d1e4d3cf684fb0746f31e83354368e2c650ceb and preview f2686c075a2a11e6b7267bfae41eaef8c9b0cd60, successful workflow job 144904801927. Documentation only in this checkpoint; no logo, design, catalogue, checkout or production change implied.

## 10. Owner-approved hybrid checkout architecture — 4 December 2026
Authority: owner approved the proposed hybrid purchasing and revised quotation workflow. This supersedes the blanket checkout block requiring every product to be quoted, but does not authorise live transactions or assume catalogue prices imply stock confirmation.

- Confirmed price AND available quantity, with valid confirmation: permit direct checkout. Unconfirmed price OR availability: accept into basket, clearly identify pending lines and allow submission of a quotation request. Mixed baskets may be quoted together or split so confirmed items can be purchased separately without losing pending items.
- Generate unique server-side GW-Q reference; preserve customer identity/contact, basket lines, quantities, displayed prices, timestamps and requested fulfilment. Notify owner via dashboard, email and authorised WhatsApp integration. Never silently discard pending lines.
- Owner dashboard: show supplier identity and internal cost privately; verify supplier price, available quantity and lead time; apply approved supplier-specific selling price rules; mark unavailable lines; optionally offer alternatives subject to customer selection; save versioned quote. Do not globally change catalogue price based on a single quote without separately authorised price update.
- Send customer secure authenticated or expiring scoped link to revised checkout, with original versus revised prices, availability, lead time, alternatives and clear VAT-inclusive totals. Default quote validity 24 hours, adjustable by owner; expiry cannot exceed supplier confirmation/reservation validity.
- Customer may accept selected lines, remove items, reduce quantities within confirmed limits, or decline quotation. Increases beyond confirmed quantity require reconfirmation. Recalculate R35 packaging per unit and delivery quote after selection changes; free pickup, no invented delivery costs. Final payment only after explicit acceptance of exact revision, selection and final total.
- Server is authoritative: validate price/stock confirmation, ownership, quote revision, expiry, quantity limits, delivery quote binding and totals; never trust browser prices or client-provided supplier cost. Store immutable revision history and acceptance snapshot. Use atomic/idempotent order creation and payment handling; unique GW-O reference; prevent duplicate payment/order and stale quote acceptance. Require reacceptance after changes. Revalidate or reserve stock before payment where supported.
- Statuses: request received → supplier confirmation → revised quote sent → awaiting acceptance → awaiting payment → paid → supplier order/preparation → collection/dispatch ready → completed; also declined, expired, cancelled and unavailable line states. Customer follow-up only via permitted channels; protect private data and avoid duplicate notices.
- P06/P07/P10/P13 implementation: extend existing supplier-quote and store-checkout architecture rather than replace it. Use isolated test data, mock notifications and payment flows; no production migrations, real messages, live order creation or payment activation without appropriate approval.
- Acceptance: mixed cart, price increase/decrease, unavailable line, partial acceptance, quantity changes, quote expiration/supersession, unauthorised access, tampered totals, duplicate submission, delivery requote, pickup, notification and mock payment tests. Verify customer and owner views in preview. Keep existing Planetworld pricing policy and storefront architecture unchanged.

## 11. Owner-approved secure collection and anti-fraud gate — 4 December 2026
- Pickup remains free; R35 packaging per unit remains applicable. No walk-in release of online orders. Owner-approved appointment and nominated collector required.
- Independently verify cleared funds or trusted provider payment confirmation; proof-of-payment uploads alone never authorise release. Review fraud flags, reversals and high-value orders manually. Recheck payment and hold status at release.
- Issue cryptographically random single-use collection PIN to verified customer contact only, after owner approval. Store keyed verification digest, not plaintext; bind to order, collector and appointment; expire, revoke on changes, limit attempts durably and lock suspicious attempts. No PIN or sensitive contact details in logs or public URLs.
- At collection, authorised staff verify nominated collector's photo ID in person and PIN. Minimise retained identity data; record verification outcome rather than ID image/number by default. Third-party collection requires prior customer authorisation, owner approval and reissue.
- Server-side atomic release transaction must enforce staff authorisation, current payment, no holds, appointment, collector verification, correct PIN, attempt limit and unconsumed state. Record release time, actor, item snapshot and acknowledgement; prevent concurrent/double release. Fail closed; owner can postpone/revoke, never bypass payment and release controls.
- Physical safety: controlled access, designated monitored handover area, no stockroom access, discreet prepacked orders, cashless preference, panic alarm/armed response where available, staff safety first; never confront threats. Owner must confirm physical controls before launch; software cannot establish premises safety.
- P07/P09/P10/P14 mandatory release gate: isolated tests for unpaid/reversed orders, forged payment claims, wrong/expired PIN, repeated attempts, collector changes, unauthorised staff, holds, duplicate/concurrent release, privacy and audit integrity. No live payment/order changes or real notifications during preview.

## 12. International hybrid-commerce benchmarking — 4 December 2026
Owner requested seamless integration of best international strategies. Read [INTERNATIONAL_HYBRID_INTEGRATION.md](INTERNATIONAL_HYBRID_INTEGRATION.md) for evidence, exact adaptations, release priorities and acceptance tests. Extend existing P05/P06/P07/P08/P09/P10/P13; do not create competing architecture. Release A is trading-critical; B may proceed in parallel without delaying launch; C remains deferred. Research and specification recorded; implementation remains open. Existing supplier pricing, secure collection, preview-only and production approval constraints remain unchanged.

## 13. Implementation checkpoint — 10 December 2026
- Starting canonical head `4c803a2aedffb94b40ec5c262a0ff451f36daee3`; stocked preview branch remains `f2686c075a2a11e6b7267bfae41eaef8c9b0cd60`. Respect 9 Dec single audio editor boundary; no catalogue edits. P06/P07: hardened existing pure hybrid quote rules so the verified courier rate must match the server-derived destination hash as well as quote revision and selected quantities; pickup rejects residual delivery quote data; invalid persisted quote ID or SKU fails closed. Added/expanded regression tests. Local Node 22.16.0 test execution: 7 passed, 0 failed (source blob expected `643a0ec6ad909f21d42a5971c23b8c9d20da35f5`; test blob expected `76c42cd013757f59ea862cb59e1f290e74064a75`; local test import adjusted only for temporary directory). This checkpoint is code/test progress, not end-to-end acceptance.
- P06/P07 remain OPEN: integrate authenticated server-owned destination verification with existing shipping-quote signature, persistent versioned basket acceptance and atomic order creation; test in isolation. P09/P10 secure collection helper still requires durable transactional integration. Legacy supplier-quote endpoint still supports single-item offers. P13 payment readiness failed in 9 Dec run 48223116922; merchant activation remains gated. Do not trigger old empty-store preview workflow from main: it explicitly verifies zero products, conflicting with stocked preview. Production remains HOLD; no deployment, credits, supplier edits, database writes or payment activation.
