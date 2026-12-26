# Supplier source policy

**Effective owner direction: 26 December 2026**

Supplier source material must not be stored in or mixed into the application repository. This repository is for the Get Wired AutoWorx store application, approved customer-facing catalogue data, product media intended for the store, supplier-neutral mappings, tests and technical documentation.

## Unified store catalogue

ASC and Electrocity products are to be incorporated into one customer-facing Get Wired AutoWorx catalogue. They remain separate source systems and must retain independent provenance:

- **ASC** — preserve the original ASC supplier code, source description, dimensions, catalogue reference and any supplier-specific attributes.
- **Electrocity** — preserve the original Electrocity supplier code, source description, dimensions, catalogue reference and any supplier-specific attributes.
- **Get Wired identity** — assign/retain a unique Get Wired public SKU independently of either supplier's code.
- **Matching** — do not merge records solely because names or descriptions appear similar. Require verified identity/specification equivalence; retain supplier-specific offers and traceability.
- **Fitment** — generic product-family classification is acceptable when no part number or vehicle fitment is supplied. Never infer vehicle-specific fitment from a generic category.

## Repository boundary

Do not add supplier catalogues, buyer guides, price lists, source spreadsheets, supplier image dumps, source PDFs, or supplier ZIP packages to this repository. Keep originals in the separately controlled supplier-source archive/workspace. Only derived, reviewed store assets and the minimum required provenance metadata may be committed here.

Existing legacy files under `suppliers/` are **not yet cleared for deletion**. They must first be inventoried, verified against an external archive, and checked for workflow/build references. Until that migration is complete, do not add new source files to those folders. Their presence is legacy state, not approval to continue storing supplier documents here.

## Release and data safety

- Candidate catalogue data remains review-only until validation and owner approval.
- Do not change live stock, pricing, active flags, orders, Supabase, production hosting, or `main` without explicit approval.
- Keep supplier attribution and original source references available for audit, but do not expose internal supplier documents to customers.
- A unified storefront does not mean supplier records or source files are mixed together.
