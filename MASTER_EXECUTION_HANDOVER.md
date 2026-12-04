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
| P06 | Cart and checkout: use existing implementation; test quantity, removal, persistence, totals, customer fields, reference generation and validation in isolated sandbox. | Deterministic calculation tests and end-to-end mock order; no live customer writes or payment. |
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
