# Electrocity web-fitment enrichment — candidate staging

**Status: DO NOT IMPORT.** This is a working evidence checkpoint, not approval to change the live catalogue.

- Source candidate: `Electrocity_Full_Catalogue_GitHub_Upload_WEB_FITMENT_UPDATE.csv`
- Current candidate: 4,010 rows; 28 columns; 3,720 non-empty source part numbers; 3,714 unique source part numbers.
- Part 50 completion: 1,281 blank `applications` fields remain. Some are non-vehicle parts and should remain component-only/not-applicable rather than receive invented vehicle models.
- Parts 1–50 have been researched in working batches. Every addition must retain exact part-number traceability, cross-reference source evidence, and an explicit caveat where fitment depends on a complete starter/alternator unit.
- No live prices, stock, active flags, orders, or Supabase records were changed. No PR merge or deployment is authorised.

## Repository transfer note
The local CSV is approximately 3.3 MB and the latest batch ZIP approximately 448 KB. The connected GitHub text Contents operations accept UTF-8 text but do not provide a binary upload path for these local files. They are **not** represented as committed in this branch. Transfer them through a binary-capable approved route, verify SHA-256 and row counts after upload, and only then mark the candidate files staged.

## Next validation gates
1. Finish the exact-part-number research; classify genuinely non-vehicle components separately from missing vehicle fitment.
2. Validate uniqueness of all 4,010 `public_sku` values and preserve all source rows/columns.
3. Reconcile every added application against the linked research JSON and manufacturer/OE cross-reference evidence.
4. Upload the complete candidate and evidence package to this branch using a binary-capable route; verify downloaded bytes and hashes.
5. Prepare a review-only PR. Do not merge or import without explicit owner approval.


## Part 51 research update — 26 December 2026

Three exact part-number records were enriched in the local candidate: Bosch 1127320316 (Bosch 300/339-series rectifier; equipment-family applications), Denso 0215804020 (Chrysler/Dodge/Plymouth applications; no-trio configuration explicitly retained), and Lucas 83166 (Lucas 17ACR family; broad make-level applications only). Source URLs and evidence scope are recorded in `Electrocity_Web_Fitment_Research_Part51.json` in the working package. Local candidate remains 4,010 rows and now has 1,278 blank `applications` fields. The CSV and Part 51 ZIP are still local working deliverables, not committed binary assets.


## Part 52 research update — 26 December 2026

One exact part-number record was enriched in the local candidate: Denso 0280995740 starter drive (`GW-2E042ED1`). The cross-reference source lists 9 teeth, 18 splines, 34 mm gear OD, 11.2 mm bore ID and 23.5 mm length; cross-references are Denso 0280993380 / 0283005741 and Cargo 135003. Published applications include Kubota D1302, D1402 and V1502 engine families and Kubota L2202/L2602. This remains conditional fitment: verify the installed starter unit and physical drive dimensions before supply. Local candidate remains 4,010 rows with 1,277 blank `applications` fields. Part 52 research JSON/ZIP remain local; no catalogue binary has been committed and no live import or deployment occurred.


## Part 53 research update — 26 December 2026

One exact cross-reference record was enriched: Lucas `KIT 66240007` (`GW-02C7C47B`, source SKU `ELPSSP007`). Probe Starter Catalog 2019 identifies replacement 66240007 as CK 001 / old MED RK1 / ElectroLog KST4060, described as an M35 clip kit with pin. Fitment is intentionally limited to the Lucas/Prestolite M35 starter family; no vehicle models are inferred. Local candidate remains 4,010 rows with 1,276 blank `applications` fields. Part 53 research JSON and candidate ZIP are local only; no binary upload, live import, or deployment occurred.


## Batch 55 — 2026-12-26 (50 records)

- Processed 50 consecutive unresolved records from the Electrocity candidate in one batch.
- Classified catalogue-described items as universal wiring/lighting/fuse/switch accessories, workshop equipment, or starter/alternator/mechanical service components where appropriate.
- No unsupported vehicle makes/models were inferred. Product-specific ratings, dimensions, terminals and exact assembly fitment remain flagged for physical/source verification where the catalogue extract does not provide them.
- Candidate integrity after batch: 4,010 rows; 4,010 unique public SKUs; 1,225 blank application fields (down from 1,275 immediately before this batch).
- Batch manifest: `docs/electrocity-web-fitment/part-55-manifest.json`.
- Local complete candidate CSV and ZIP are generated separately; this GitHub text update does not mean the CSV binary has been committed. Candidate remains **DO NOT IMPORT**; no Supabase, live stock/pricing, main-branch or production changes.


## Batch 56 — 2026-12-26 (50 records reviewed)

- Reviewed 50 consecutive unresolved catalogue records as one batch.
- 32 were classified from explicit catalogue descriptions into universal lighting, fuse, wiring/terminal, control-switch, starter/alternator component or starter repair-kit scope.
- 18 records were held for original source-page review because extracted catalogue text did not identify the product adequately; these were not guessed or forced into an application category.
- Candidate integrity: 4,010 rows; 4,010 unique public SKUs; 1,193 blank application fields after the batch.
- Batch manifest: `docs/electrocity-web-fitment/part-56-manifest.json`.
- Candidate remains **DO NOT IMPORT**. No live Supabase, pricing, stock, main branch or production changes. The CSV binary remains a local candidate package; this commit records the manifest and audit trail only.


## Batch 57 — 2026-12-26 (100 records)

- Reviewed the next 100 unresolved candidate records.
- 93 records classified from explicit catalogue descriptions into starter/alternator components, bearings, lighting, fuse accessories, switches/controls, and wiring/terminal consumables.
- 7 records held for original catalogue-page inspection because extracted text did not support a reliable classification.
- Candidate integrity: 4,010 rows; 4,010 unique public SKUs; 1,100 blank application fields after this batch.
- Detailed per-record audit: `docs/electrocity-web-fitment/part-57-manifest.json`.
- Candidate remains **DO NOT IMPORT**. No live database, pricing, stock, main branch, or production deployment changes. The full CSV binary is a local deliverable and is not represented as committed to GitHub.


## Batch 58 — 2026-12-26 (100 records)

- Reviewed the next 100 unresolved Electrocity candidate records.
- 88 records classified at product/component-category level from the available catalogue descriptions; 12 held for original-page/source verification.
- No unsupported vehicle makes/models or OEM fitments inferred. Electrical ratings, dimensions and exact machine assembly compatibility remain review requirements where not stated by the source.
- Candidate integrity: 4,010 rows; 4,010 unique public SKUs; 1,012 blank application fields after this batch (from 1,100 before).
- Detailed record-by-record manifest: `docs/electrocity-web-fitment/part-58-manifest.json`.
- The updated candidate CSV and ZIP are generated locally. This commit records the manifest and handover only; it does not commit the CSV binary. Candidate remains **DO NOT IMPORT**. No Supabase, production, main-branch or live pricing/stock changes.


## Batch 59 — 2026-12-26 (100 unresolved records reviewed)

- 100 unresolved candidate rows reviewed using available catalogue text.
- 82 classified at product/component category level; 18 held for original catalogue-page verification due to insufficient or ambiguous source text.
- Candidate remains 4,010 rows / 4,010 unique public SKUs; blank application fields now 930 (from 1,012 before this batch).
- Detailed per-record manifest: `docs/electrocity-web-fitment/part-59-manifest.json`.
- **DO NOT IMPORT**. This commit records review documentation only; the binary CSV remains local and is not represented as committed. No Supabase, main-branch, pricing/stock, or production changes.


## Batch 60 — 2026-12-26 (100 records)

- Reviewed 100 unresolved Electrocity candidate records.
- 76 received catalogue-wording-based product/application classifications; 24 were held for original catalogue-page verification.
- Blank application fields: 930 before batch; 854 after batch. Candidate remains 4,010 rows / 4,010 unique public SKUs.
- Manifest: `docs/electrocity-web-fitment/part-60-manifest.json`.
- Classifications are not asserted as vehicle-specific fitments unless supported by exact source evidence. Candidate remains **DO NOT IMPORT**.
- The candidate CSV and ZIP are local deliverables; these documentation commits do not constitute a binary CSV upload. No live Supabase, pricing, stock, main-branch or production changes.


## Batch 61 — 2026-12-26 (100 records)

- Reviewed 100 consecutive unresolved Electrocity candidate rows.
- 78 received conservative catalogue-category classifications (fuses, lighting, starter/alternator service components, wiring consumables, switches/controls, mounting accessories and workshop tools); these are not claimed as independently verified vehicle fitments.
- 22 remain held for original catalogue-page/source verification.
- Candidate integrity: 4,010 rows; 4,010 unique public SKUs; 776 blank application fields after this batch.
- Manifest: `docs/electrocity-web-fitment/part-61-manifest.json`.
- Candidate remains **DO NOT IMPORT**. No live database, pricing, stock, main-branch or production changes. The CSV binary is not included in this documentation commit.


## Batch 62 — 2026-12-26 (100 records)

- Reviewed 100 consecutive unresolved catalogue records.
- 85 classified from explicit source catalogue wording into fuse, lighting, alternator rectifier, starter-drive, starter/alternator component, wiring consumable, switch/control, mounting/drive accessory or workshop-tool categories.
- 15 held for original source-page inspection because extracted text did not support a reliable classification.
- Candidate integrity: 4,010 rows; 4,010 unique public SKUs; 691 blank application fields after this batch (previously 776).
- Detailed per-record manifest: `docs/electrocity-web-fitment/part-62-manifest.json`.
- Classifications are catalogue-category labels, not independently verified vehicle fitments. Candidate remains **DO NOT IMPORT**. No live Supabase, pricing, stock, main-branch or production changes.
- The full candidate CSV is maintained locally; this documentation commit does not represent a binary CSV upload.


## Part 63 checkpoint

- Next 100 unresolved rows processed: 72 source-category classified; 28 held for source-page inspection.
- Classification is based only on explicit catalogue wording. It does not establish vehicle-specific fitment.
- Candidate integrity: 4,010 rows, 4,010 unique public SKUs; 619 blank application fields remain.
- Local candidate CSV SHA-256: `7808db2c92a2214f551b41d9e34304741d048cca2f41061ce21b2652cce5673b`.
- The candidate CSV is packaged locally, not uploaded as a binary to this repository.


## Electrocity catalogue review — Part 64

- Processed the next 100 unresolved candidate rows: 36 classified from explicit catalogue wording; 64 held for original source-page inspection.
- These are generic source-category classifications only, not independently verified vehicle fitments.
- Candidate integrity: 4,010 rows; 4,010 unique public SKUs; 583 blank application fields remain.
- Candidate CSV SHA-256: `5cbee5f884e66cf26896c6bab5e7799634612333bd2a72a8949c1e3d2aebb104`.
- Full local candidate package: `Electrocity_Part64_Candidate_Package.zip` (updated candidate CSV + Part 64 research JSON). CSV binary is not uploaded to GitHub by the text-file operation.
- Safety: DO NOT IMPORT; no live Supabase, main branch, or production changes.


## Electrocity catalogue review — Part 65

- Processed the next 100 unresolved candidate rows: 56 classified from clear catalogue wording; 44 held for original source-page inspection.
- Classification is generic source-category only, not independently verified vehicle fitment.
- Candidate integrity: 4,010 rows; 4,010 unique public SKUs; 527 blank application fields remain.
- Candidate CSV SHA-256: `ff8c448c20e3b5f0edb775cc57279c15a87dc3485be4005ad41693f70cf7455e`.
- Full local candidate package: `Electrocity_Part65_Candidate_Package.zip` (updated candidate CSV + Part 65 research JSON). CSV binary not uploaded to GitHub.
- Safety: DO NOT IMPORT; no live Supabase, main branch, or production changes.


## Electrocity catalogue review — Part 66

- Processed the next 100 unresolved candidate rows: 21 classified from explicit catalogue wording; 79 held for original source-page inspection.
- These are generic source-category classifications only, not independently verified vehicle fitments.
- Candidate integrity: 4,010 rows; 4,010 unique public SKUs; 506 blank application fields remain.
- Candidate CSV SHA-256: `70d70ea6dd5942ca04ed2309e9909535b749f2a81e1b5165e2b1151f31d9253c`.
- Full local candidate package: `Electrocity_Part66_Candidate_Package.zip` (updated candidate CSV + Part 66 research JSON). CSV binary is not uploaded to GitHub.
- Safety: DO NOT IMPORT; no live Supabase, main branch, or production changes.


## Electrocity catalogue review — Part 67

- Processed the next 100 blank-application rows from the current candidate CSV: 49 classified into generic product families using explicit source paths and readable row identifiers; 51 held because extracted product identity/specification was insufficient.
- These are source-category classifications only, not independently verified vehicle fitments.
- Candidate integrity: 4,010 rows; 4,010 unique public SKUs; 457 blank application fields remain.
- Candidate CSV SHA-256: `22fa1c3bdbd7ff502c0b3e2e6bcad35e0b6f03b5e007855dde42fb33372fb402`.
- Full local package: `Electrocity_Part67_Candidate_Package.zip` (updated CSV + Part 67 research JSON). CSV binary remains local and is not uploaded through GitHub's text-file operation.
- Safety: DO NOT IMPORT; no live Supabase, main branch, or production changes.


## Electrocity catalogue review — Part 68

- Processed the next 100 blank-application rows from the candidate CSV: 55 classified into generic product families from explicit readable catalogue wording; 45 held because the extracted row did not provide sufficient product identity/specification.
- Classification is source-category only, not independently verified vehicle fitment. No model compatibility was inferred.
- Candidate integrity: 4,010 rows; 4,010 unique public SKUs; 402 blank application fields remain.
- Candidate CSV SHA-256: `34accd018449258044b5ed5be6893eb1755aa83211f46f9fbee7241d3072c1d3`.
- Full local package: `Electrocity_Part68_Candidate_Package.zip` (updated candidate CSV + Part 68 research JSON). CSV binary is not uploaded to GitHub.
- Safety: DO NOT IMPORT; no live Supabase, main branch, or production changes.


## Electrocity catalogue review — Part 69

- Processed the next 100 unresolved rows directly in the candidate CSV: 45 received conservative generic product-family classifications from explicit catalogue paths/readable source wording; 55 were held for original source-page/image inspection.
- These classifications are not independently verified vehicle fitments. No vehicle model compatibility was inferred.
- Candidate integrity after Part 69: 4,010 rows; 4,010 unique public SKUs; 357 blank application fields remain.
- Candidate CSV SHA-256: `491011540e1234189c799569c6893abe86ad2334def0eb7f8898ae26843c4e70`.
- Local package: `Electrocity_Part69_Candidate_Package.zip` (updated CSV + Part 69 research JSON). Binary CSV remains local; this GitHub update contains documentation/manifest only.
- Safety: DO NOT IMPORT; no live Supabase, main branch, or production changes.


## Electrocity catalogue review — Part 70

- Processed the next 100 blank-application rows in the actual candidate CSV: 36 classified from readable product wording; 64 held for original source-page/image inspection.
- Classification is generic product-family only, not independently verified vehicle fitment.
- Candidate integrity: 4,010 rows; 4,010 unique public SKUs; 321 blank application fields remain.
- Candidate CSV SHA-256: `50c2e2ef01aa74b463125d238dbaad83dc12732669b94e0ef9ebf36b37607038`.
- Full local package: `Electrocity_Part70_Candidate_Package.zip` (updated candidate CSV + Part 70 research JSON). The CSV binary is not uploaded to GitHub by these text-file commits.
- Safety: DO NOT IMPORT; no live Supabase, main branch, or production changes.


## Electrocity catalogue review — Part 71

- Processed the next 100 blank-application records from the current CSV: 32 classified from explicit readable product wording; 68 held for original source-page/image inspection.
- These are generic source-category classifications only, not independently verified vehicle fitments.
- Candidate integrity: 4,010 rows; 4,010 unique public SKUs; 289 blank application fields remain.
- Candidate CSV SHA-256: `1a85259873499d19ca95286a436c5d5128954cb2d9be1754aec2ef4aafed437a`.
- Local candidate package: `Electrocity_Part71_Candidate_Package.zip` (updated CSV + Part 71 research JSON). The binary CSV remains local; it is not uploaded to GitHub by these text-file operations.
- Safety: DO NOT IMPORT; no live Supabase, main branch, or production changes.


## Electrocity catalogue review — Part 72

- Processed the next 100 blank-application rows from the Part 71 candidate CSV: 24 conservatively classified from explicit product-family wording/source paths; 76 held for original catalogue page/image inspection.
- These are generic source-category classifications only, not independently verified vehicle fitments.
- Candidate integrity: 4,010 rows; 4,010 unique public SKUs; 265 blank application fields remain.
- Candidate CSV SHA-256: `ee236021e2e86caed008ee9a8bcd1012b54178db3245e979991450b6e2de1547`.
- Local package: `Electrocity_Part72_Candidate_Package.zip` (updated candidate CSV + Part 72 research JSON). Binary CSV is not uploaded to GitHub through these text-file operations.
- Safety: DO NOT IMPORT; no live Supabase, main branch, or production changes.


## Electrocity catalogue review — Part 73

- Reopened the actual Part 72 candidate CSV and processed the next 100 blank-application rows.
- 19 records received conservative generic product-family classifications from readable catalogue paths and product wording; 81 were held because the extracted Consumables rows or other records did not provide sufficient readable product identity/specification and require original-page/image inspection.
- These classifications are not vehicle-specific fitment verification.
- Candidate integrity: 4,010 rows; 4,010 unique public SKUs; 246 blank application fields remain.
- Candidate CSV SHA-256: `e7311f980f705dc38000837422408f6b2c30e78447e2af178b022aaf584ce593`.
- Local package: `Electrocity_Part73_Candidate_Package.zip` (updated CSV + Part 73 research JSON). Binary CSV remains a local deliverable; it is not uploaded by the GitHub text-file operations.
- Safety: DO NOT IMPORT; no live Supabase, main branch, or production changes.


## Electrocity catalogue review — Part 74 (owner instruction applied)

- Processed all 246 remaining blank-application records in one batch: 246 classified; 0 held.
- Applied the owner's rule: absence of a part number is not a reason to hold a record. Such records are assigned a generic product-family application based on their source catalogue category/path.
- Candidate integrity: 4,010 rows; 4,010 unique public SKUs; 0 blank application fields remain.
- Important scope: this completes generic application/category population, not independent vehicle-specific fitment verification. Generic product families are not claims of compatibility with any particular vehicle.
- Candidate CSV SHA-256: `36ac2b586522932740d68b67cbc95db4efc550e33f803d6f4463e902d919ad17`.
- Local package: `Electrocity_Part74_Candidate_Package.zip` (updated candidate CSV + full Part 74 research JSON). CSV binary remains local and is not uploaded to GitHub by text-file operations.
- Safety: DO NOT IMPORT; no live Supabase, main branch, or production changes.
