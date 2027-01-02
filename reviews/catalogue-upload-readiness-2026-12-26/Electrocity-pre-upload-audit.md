# Electrocity catalogue pre-upload audit — 26 December 2026

**Source:** `suppliers/Electrocity/Auto Electrical Spares/Electrocity_Full_Catalogue_GitHub_Upload.csv`
**Source blob SHA-1:** `2e2a09c9b5fd71c8a57a6b89aff9ac32149727e2`
**Bytes:** 3,348,264
**Disposition:** HOLD — draft review data, not an approved store import.

## Verified CSV structure

- 4,010 data records; 28 columns; RFC4180-style quoted-field parsing used, including escaped quotes and embedded line breaks.
- 4,010 unique public SKUs; all match `GW-[0-9A-F]{8}`; no duplicate public SKUs.
- 3,686 records have a source SKU; 324 have no source SKU.
- 197 distinct source-SKU values are reused across records (466 rows carry the reused-source-SKU review status).
- 59 rows carry the duplicate-source-review status.
- 3,938 records claim an image is matched in the uploaded image ZIP; 72 report an image absent from the uploaded image ZIP.
- 169 descriptions are blank.
- 1,269 applications are marked `NOT_DETECTED_REVIEW`.
- 189 part numbers are marked `NOT_DETECTED_REVIEW`.
- Review status distribution:
  - `DRAFT_REVIEW_REQUIRED`: 3,485
  - `DRAFT_SOURCE_SKU_REUSED_REVIEW`: 466
  - `DRAFT_DUPLICATE_SOURCE_REVIEW`: 59
- Upload flags:
  - `OK`: 3,723
  - blank description/source-page text/generic product name review: 169
  - image absent from uploaded archive: 68
  - source-page text/generic description review: 23
  - generic product name review: 20
  - generic description + missing image: 4
  - generic description review: 3

## Blocking conditions

1. Every row is explicitly in a DRAFT review status. No row is independently approved for import.
2. The CSV reports 72 image assets missing from the image archive. The archive contents have not been independently inspected in this audit.
3. Supplier source codes are missing on 324 rows and reused on 197 distinct source-code values. Preserve distinct source identities; do not auto-merge or invent replacement supplier codes.
4. Application/fitment evidence is unresolved on 1,269 rows; part-number evidence is unresolved on 189 rows.
5. 169 product descriptions are blank. The source does not authorise filling these gaps with invented details.
6. Cross-part reconciliation, image-to-product identity checks, image SHA-256 manifest verification, category mapping, and independent visual/source review have not been completed.

## Import decision

**Do not upload these 4,010 rows as live catalogue products yet.** Keep them as supplier intake candidates. Customer-facing supplier pricing/stock must remain Price On Request / availability to be confirmed; do not derive retail prices from unverified cost data.

Next required processing:
- inspect all six image ZIP parts and the catalogue data ZIP;
- reconcile each row to the exact source page and image;
- resolve missing/reused source identifiers without merging different products;
- verify names, descriptions, applications, ratings and category paths against source pages;
- build the six-sheet import workbook, manifest.csv, QA_Report.txt and per-part ZIPs below 24,000,000 bytes;
- run `scripts/supplier_intake_gate.py` and obtain independent per-SKU visual/source review.

This report is audit-only and is not a release approval.
