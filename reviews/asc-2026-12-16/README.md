# ASC photo review • 16 December 2026

Review only. No stock, prices, imports or publication. Source snapshot 770394a5a67d0e8453e9d9e90b690d5ab738bdf8. This inventory contains no original PDFs, dealer codes or cost data.

## Reading the register

The 10 original PDFs cover 120 pages. Counted 1,649 distinct card frames with one code panel each. All 36 frames without embedded photo fragments were visually inspected and say Image on Request. Do not substitute a neighbour's photo. A card count is not a unique product count or a listing approval.

| Catalogue | Pages | Cards | No photo |
| --- | ---: | ---: | ---: |
| Specialised Tools | 9 | 114 | 0 |
| Aerials | 7 | 78 | 0 |
| Automotive Globes | 11 | 158 | 0 |
| Automotive Sensors | 9 | 106 | 0 |
| Automotive Switches | 22 | 368 | 2 |
| Fuses | 13 | 187 | 1 |
| Car Mats | 11 | 144 | 27 |
| Fuel Pumps | 12 | 129 | 0 |
| KT Wheel Covers | 9 | 112 | 0 |
| Lubricants Chemicals and Cleaning | 17 | 253 | 6 |

The current three-family revision 2 manifest supplies 354 identities across 365 cards. All 354 downloaded WebP files decoded at 800 × 800 and matched the manifest SHA-256. Eleven previously withheld references remain excluded. The other seven families need their own crosswalks. Source ordinal only describes reading order within a PDF. Card position restarts on each page and runs left to right, then top to bottom.

## Photo checks

Compared the expected source card with the corresponding repository image on white. The similarity column is cosine similarity of blurred RGB foreground on a 96 × 96 canvas. It is a triage measure, not an identity guarantee. For 336 of 354 the expected card was the closest in that family. The 18 other matches and four further scores below 0.85 were reviewed side by side, along with 28 distributed controls. No SKU remapping was justified by that comparison. No human acceptance or full-resolution signoff is implied.

- VISUAL_RECHECK covers those 22 cases. Review GWAG-043, 048, 049, 098, 100, 105, 108, 123, 125 and GWFP-026, 037 for clipped edges or light detail loss. Preserve the original connectors, leads, transparent glass, pale mesh and full outlines.
- VISUAL_SAMPLE covers the other 28. Inspect residual lettering in GWCA-061 and GWFP-129, and compare GWFP-015 against the complete lower end. Check the actual preview separately because later photo replacements may differ.
- GWAG-072 page 6 card 15 gives 12V and 12–24V. GWAG-120 page 9 card 4 has a 12V 2W marking versus 1.2W in the caption. Both contradictions occur in the originals. Require supplier clarification or exclude from release.
- HASH_CHECKED records byte identity only. UNMAPPED denotes no link to the three-family manifest. WITHHELD preserves earlier exclusions. NO_SOURCE_PHOTO requires an exact source photo.

## Coordination

Use the same checkout and review PR. For each issue record the source hash, page, position, reference, image hash, observed discrepancy and proposed action. Do not overwrite approved files or infer vehicle fitment. The existing automated Gemini CLI restrictions still apply. No Gemini execution or source upload has been confirmed.

## Workbook reconciliation

All 15 archive blob IDs at 770394a5a67d0e8453e9d9e90b690d5ab738bdf8 match the pinned intake from e7f8710edf1e488d45b5a94c36d9c55e1f5bc996 and the local originals. The filtering rules come from asc-reconciliation-source.json at 7915a38213a2cd52e69f10bd39fdb3645d76de6b. The additional holds reflect the December 14 packaging review and the two source conflicts above.

| Family | Workbook rows | Candidates | Held |
| --- | ---: | ---: | ---: |
| A10 tools | 114 | 90 | 24 |
| Aerials | 78 | 77 | 1 |
| Globes | 158 | 153 | 5 |
| Sensors | 106 | 97 | 9 |
| Switches | 368 | 333 | 35 |
| Fuses | 187 | 183 | 4 |
| Car Mats | 117 | 98 | 19 |
| Fuel Pumps | 129 | 122 | 7 |
| Total | 1,257 | 1,153 | 104 |

27 Car Mats cards without photos were already absent from the filtered workbook. The other three missing photos are GWSW-027, GWSW-102 and GWAF-187. GWCM-108 remains discontinued. The historical six-family candidate count of 882 falls to 880 with both globe conflicts set aside. No customer listings changed. Intake PNG hashes are distinct from the processed WebP hashes.

Run from the repository root with Python, Pillow and openpyxl. Use a private local folder of the exact pinned ZIPs for the optional rebuild. Compare its output to intake.csv before accepting any changes.

```
python scripts/check_asc_source_register.py
python scripts/rebuild_asc_intake_review.py <zip-directory> reviews/asc-2026-12-16/pins.json <new-output.csv>
python tests/test_globes_release.py
```

This is an inventory and exclusion audit. Visual identity, part compatibility, full technical transcription and hosted acceptance remain separate checks. Never copy review files into the public store package.
