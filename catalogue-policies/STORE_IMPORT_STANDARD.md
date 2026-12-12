# Permanent commercial supplier intake standard — revised 11 December 2026

Owner-approved practical standard. All new ZIPs must pass structural validation and independent source/visual review. Exclude individual defective or unverifiable products; do not reprocess or reject commercially suitable records unnecessarily.

- 800 × 800 transparent PNG, exact product, commercial quality, complete product and genuine markings. Remove all retail packaging, boxes, plastic bags, blister packs, cards and packaging labels. No invented replacements or reconstruction of hidden details.
- Minor cosmetic imperfections and subtle Get Wired watermark are acceptable. Significant halos, distracting catalogue remnants, pixelation or misleading product imagery are not.
- Additional accessories visible but not included: retain commercially suitable image and add “Accessories pictured are not included” to description, only where accurate. Identify specific accessories where known.
- Accurate SKU, product name, description, relevant application, source page, category, brand where known. Do not invent brand, OEM status, compatibility or specs. Missing non-essential specs acceptable; applicable safety-critical ratings must be verified. Preserve supplier pricing privately; use price and stock availability to be confirmed where appropriate.
- Identical images for genuine variants permitted only with original catalogue verification. Separate correctly named PNG for each product row; no duplicate conflicting SKUs.
- ZIP <24,000,000 bytes; matching workbook rows and PNGs; manifest.csv exact relative filenames and SHA256 hashes; QA_Report.txt. Six worksheets: Approved Products, Excluded Products, Image Verification, Duplicate Analysis, Category Mapping, QA Summary. Consolidated master separate.
- Run `python scripts/supplier_intake_gate.py package.zip`: exit 1 rejected, 2 structural pass pending independent review, 0 independent review attested, not automatic proof of visual/source accuracy.
- Independent reviewer JSON tied to package SHA256, reviewer, and exact per-SKU image SHA256. True flags: exact_product_verified, no_retail_packaging, commercial_image_quality, complete_product, source_text_verified, safety_ratings_verified, accessory_disclosure_verified. If accessories_not_included is true, required notice must appear. Identical image hashes require shared_image_variant_verified=true for each affected SKU. Use --independent-review review.json. Do not trust supplier's self-declared QA.
- Cross-part reconciliation, existing catalogue duplicate comparison, category mapping, verified prices, confidentiality review remain mandatory. No customer-facing supplier costs/private references.

## Marine category routing — permanent owner directive

Marine rigging and hardware, stainless-steel and galvanised marine fittings belong under **Marine**. Use meaningful subcategories, including eye fittings and U-bolts, snap hooks and clips, hinges, shackles and marine hose clamps. Keep Trailer & Towing independent. Preserve original supplier application and safety ratings; do not infer marine suitability from material alone. The existing 104-product reparenting scope is saved in `marine-hardware-category-routing.json`. Implement in the database and hosted preview together without changing identities, and verify before closure.
