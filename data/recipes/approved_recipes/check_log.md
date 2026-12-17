# Independent check log, 2026-12-14

Checker: independent AI agent (not a human or qualified nutrition reviewer). No source or candidate data was changed.
Scripts: `_scripts/check_extract.py`, `check_dump.py`, `check_sources.py`, `check_recipes.py`, `check_extra.py`, `check_zip.py`, `check_write_approved.py`.

## Verdicts

| Recipe | Verdict |
|---|---|
| NV-REC-001 Besan chilla | approved_for_synthetic_demonstration_not_allergy_cleared |
| NV-REC-002 Masoor dal | approved_for_synthetic_demonstration_not_allergy_cleared |
| NV-REC-003 Aloo gobi | approved_for_synthetic_demonstration_not_allergy_cleared |

NV-REC-004 to 012 were not checked.

## Sources and licences
- 51/51 registered files match sha256 and size. Extracted USDA CSVs match the zip members.
- All licence quotes in the registry were found in the saved evidence pages. These are local snapshots; the live pages were not re-fetched.
- CoFID: OGL v3.0 "except where otherwise stated"; third-party rights per row remain uncleared (already an open issue in the registry).

## Values
| Total (batch) | 001 | 002 | 003 |
|---|---|---|---|
| energy kcal | 477.82 | 525.88 | 494.14 |
| protein g | 23.83 | 32.71 | 14.10 |
| fat g | 15.59 | 12.88 | 17.18 |
| sodium mg | 783.88 | null (known part 1558.09) | 1583.66 |
| iron mg | 3.66 | 11.31 | 4.93 |
| calcium mg | 80.26 | 90.80 | 112.72 |
| raw mass g | 228 | 289 | 741 |

All recomputed values agree with the candidate files.

## Spot check of food records
Required 10: NV-FOOD-029, 039, 041, 043, 045, 046, 048, 049, 053, 058. All match raw (six nutrients, description). The same comparison was run on all 49 approved rows.
- No value mismatch. NV-FOOD-002 and 019 have no plain "Energy" row in Foundation Foods; their records carry the two Atwater values, which match raw.
- USDA "assumed zero": none of energy, protein, fat, sodium, iron or calcium in any approved SR Legacy row is flagged; vitamin B12 often is. Oil zeros for sodium, iron, calcium and protein have a blank derivation code (mostly 0 data points), so their basis is unstated.
- NV-FOOD-053 mustard seeds: energy is CoFID "N", kept null. Iron 18.5 mg matches. Species not stated.
- Spice iron matches raw: cumin 66.36, turmeric 55.0 mg/100 g. Faithful to source, but high and not verified for Indian spices.

## Findings (not repaired)
1. Energy totals mix CoFID and USDA energy definitions, while carbohydrate is left uncomputed for that very reason. USDA non-oil share: about 6%, 10%, 11% of energy for 001, 002, 003 (the error is smaller than this share). Candidate files do not state it.
2. Iron in 003 is 49% from cumin and turmeric; in 002, 21%.
3. Sodium per share: about 392, 519, 528 mg, mostly from added salt (1.0-1.33 g per share). Salt quantities are plausible. Iodised salt is not distinguished.
4. Match classes are defensible as demonstration matches. "exact" for UK red lentil and US cumin/turmeric means same food type, not same Indian product.
5. Diet class vegan is supported. 002 contains onion and garlic; no Jain or other observance claim is made.
6. Allergens: unknown is justified (processed dry goods, oil, salt; cross-contact not assessed). Food-level "no" for fresh produce also excludes cross-contact.

## Unknown
Cooked yield, portion weights, retention, weighed quantities, taste/method validity, allergen cross-contact, Indian cultivar/brand fit, CoFID third-party rights, originality of recipe text.

## Change after the check (2026-12-14, made by the builder, not the checker)
Combined energy totals replaced by per-dataset subtotals, and the summation rule written into each record. Ingredient values are unchanged. Script: `_scripts/split_energy.py`.
