# Electrocity derived catalogue staging

This folder is reserved for **derived, reviewable store-catalogue data and provenance metadata only**. Original Electrocity catalogues, PDFs, price lists, spreadsheets and image/ZIP source packages must remain outside this application repository.

## Current candidate checkpoint — Part 74 (26 December 2026)

- Candidate rows: 4,010.
- Unique Get Wired public SKUs: 4,010.
- Part 74 processed: 246 previously blank application records.
- Part 74 classified: 246; held: 0; remaining blank application fields: 0.
- Missing part numbers are treated as generic product-family records, not automatic holds.
- Part 74 classifications are based on source catalogue category/path only. They do not assert vehicle-specific fitment.
- Candidate CSV SHA-256: `36ac2b586522932740d68b67cbc95db4efc550e33f803d6f4463e902d919ad17`.

**Status: REVIEW CANDIDATE — DO NOT IMPORT.** The Part 74 CSV and ZIP exist as local working deliverables, not as verified committed binary files. No live Supabase, stock, price, active-state, production or `main` changes were made.

## Store integration rules

Electrocity and ASC feed one customer-facing store catalogue, but their supplier provenance must remain distinct. Preserve supplier source codes, original descriptions, dimensions/specifications and source references. Use unique Get Wired public SKUs. Do not merge apparent duplicates without specification-level evidence. Keep generic family classification separate from vehicle-specific fitment.

## Next gates

1. Verify the complete derived candidate against the source catalogue and all required columns.
2. Transfer the CSV and research evidence to the review branch using a binary-capable route, then verify downloaded bytes and SHA-256.
3. Reconcile the Electrocity candidate with the ASC-derived catalogue using verified identity/specification matching, retaining supplier-specific provenance.
4. Validate customer-facing categories, descriptions, image paths and supplier attribution.
5. Keep import/deployment blocked until owner approval.
