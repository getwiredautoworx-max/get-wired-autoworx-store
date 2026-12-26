# Unified catalogue integration policy

**Owner direction: 26 December 2026**

Get Wired AutoWorx must present one coherent customer-facing catalogue incorporating approved ASC and Electrocity products. This is a store-level integration, not a blending of supplier source files.

## Data model requirements

Each product record must retain:
- A unique Get Wired public SKU.
- Supplier identity (ASC or Electrocity) and the original supplier code, where supplied.
- Original supplier description and source catalogue reference.
- Product category/subcategory and verified technical attributes.
- Generic product-family classification where vehicle fitment is not established.
- Vehicle-specific fitment only where supported by reliable source evidence.

A supplier's missing part number is not, by itself, a reason to hold a generic product. It must not be replaced with an invented supplier code. Assign a Get Wired public SKU separately.

## Duplicate and cross-supplier matching

Do not deduplicate across suppliers by name similarity alone. Compare dimensions, electrical/mechanical specifications, images and source identifiers. Where equivalence is not established, keep separate product records. Where equivalence is established, retain both supplier source identities and supplier-specific availability/cost inputs without exposing supplier source documents to customers.

## Source-file separation

Original supplier catalogues, buyer guides, price lists, spreadsheets and source image/ZIP packages are not application assets. Store them in a separately controlled supplier-source archive/workspace. Commit only derived store data, approved store media, mappings and minimal audit metadata.

Legacy `suppliers/` files are not to be deleted until external archive integrity and all repository/workflow dependencies are verified. Do not add new source packages to the legacy folders.

## Safety gates

This policy does not authorise live price/stock changes, catalogue activation, Supabase imports, production deployment or changes to `main`. Candidate data remains review-only until the owner approves the validated integration.
