# Data quality report

Date: 2026-12-14. Written for: the founder and the developers who will use this data.

## Food records
58 candidates: 12 exact, 37 defensible but limited, 6 proxy only, 3 unusable. The 49 exact and limited records are approved (26 USDA, 23 CoFID). "Exact" means the same food and form, not Indian sampling.

| Food | Verdict |
|---|---|
| Brown chapati flour as atta; generic lentils as masoor dal; Kabuli split chickpea as chana dal; sweet orange as santra; UK vegetable ghee as vanaspati; ground mustard seed | Proxy only |
| Whole pigeon pea as toor dal; dry-matter kidney bean record; queso fresco as paneer | Unusable |

The independent checker found no value mismatch between the 49 approved records and the raw files.

## Missing Indian coverage
- **No acceptable record:** desi chana dal, kala chana, santra, vanaspati, Indian chakki atta and parboiled rice (only stand-ins).
- **Not attempted:** millets, poha, suji, gourds, hing, tamarind, jaggery.

## Recipes

| ID | Dish | Diet | Status |
|---|---|---|---|
| NV-REC-001 | Besan chilla | vegetarian, vegan | Checked, approved for synthetic demonstration, not allergy cleared |
| NV-REC-002 | Masoor dal | vegetarian, vegan | Checked, approved for synthetic demonstration, not allergy cleared |
| NV-REC-003 | Aloo gobi | vegetarian, vegan | Checked, approved for synthetic demonstration, not allergy cleared |
| NV-REC-004 | Jeera rice | vegetarian, vegan | Candidate, not checked |
| NV-REC-005 | Chapati | vegetarian, vegan | Candidate, not checked |
| NV-REC-006 | Chana masala | vegetarian, vegan | Candidate, not checked |
| NV-REC-007 | Rajma | vegetarian, vegan | Candidate, not checked |
| NV-REC-008 | Palak paneer | vegetarian | Candidate, not checked |
| NV-REC-009 | Bhindi masala | vegetarian, vegan | Candidate, not checked |
| NV-REC-010 | Baingan bharta | vegetarian, vegan | Candidate, not checked |
| NV-REC-011 | Curd rice | vegetarian | Candidate, not checked |
| NV-REC-012 | Vegetable oats upma | vegetarian, vegan | Candidate, not checked |

Full records for the checked three are in `recipes/approved_recipes/`, with `check_log.md`.

### The three checked recipes

| | Besan chilla | Masoor dal | Aloo gobi |
|---|---|---|---|
| Verified | Food IDs, values, licences, diet class | Same | Same |
| Energy, CoFID + USDA parts (kcal per batch) | 360.0 + 117.82 | 384.4 + 141.48 | 306.2 + 187.94 |
| Protein, g per batch | 23.83 | 32.71 | 14.1 |
| Sodium, mg per batch | 783.88 | not totalled (a trace value); known part 1558.09 | 1583.66 |
| Iron, mg per batch | 3.66 | 11.31 | 4.93, about half from two spices |
| Allergens | all unknown | all unknown | all unknown |

Totals add raw ingredients. They are not cooked-dish or portion values.

The checker was a separate AI agent, not a person or a nutrition reviewer. It did not check recipes 004-012.

## Risks and controls

| Risk | Control |
|---|---|
| Every checked recipe is "unknown" for all seven allergens, so any allergy filter empties the plan | Keep the rule. Demonstrate ingredient exclusion. Clear allergens only from real product-label evidence |
| Cross-contact and ingredient identity share one field | Store them separately, with evidence for each |
| CoFID and USDA define energy, carbohydrate and fibre differently | Do not combine them; show per source or not at all |
| Toor, moong, urad, whole mung, methi and mustard records rest on old literature values; several lack fibre; mustard seed lacks energy | Show "not available", never zero |
| Cumin and turmeric iron values are very high and unverified for Indian spices | Do not display iron |
| USDA assumed zeros (14 approved values) and zeros in oils with no derivation code | Keep the source code visible; do not present as measured |
| Recipes never cooked: no yield, portion or retention data | Label untested; cook and weigh before showing portions |
| SR Legacy is frozen at 2018 | Prefer Foundation records; record the version |
| Onion in most dishes; no snack; mostly North Indian | Add recipes before offering no-onion choices or a snack slot |
