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
