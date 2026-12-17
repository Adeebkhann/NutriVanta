import os,json
R=os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),'recipes')
verified=[
 "sha256 and size of all files listed in food/source_registry/sources.json (51 of 51); extracted USDA CSVs identical to the zip members",
 "licence statements present in the saved official evidence (USDA CC0 on FDC API guide; CoFID OGL v3.0 on GOV.UK publication page and OGL text)",
 "each ingredient food ID, name and raw-row description",
 "energy, protein, fat, sodium, iron, calcium values and units per 100 g against the raw CoFID/USDA rows",
 "batch totals independently recomputed from raw values (agree to 2 decimals); gaps left null",
 "arithmetic of raw edible weight; quantities labelled authored and not weighed",
 "diet class vegan/vegetarian from ingredient identities",
 "allergen status 'unknown' is consistent with the ingredient records"]
unk=["cooked yield, portion weight, nutrient retention","quantities never weighed, cooked or tasted","allergen cross-contact and additives (all 7 listed allergens unknown); allergens outside the list, including legume allergy, not assessed",
 "match to Indian cultivars and brands (UK/US samples)","CoFID per-row third-party rights not independently cleared","originality of the recipe text not verifiable"]
mix="Energy total adds CoFID kcal (available carbohydrate x 3.75, fibre excluded) to USDA Atwater kcal (carbohydrate by difference, fibre included); protein nitrogen factors may also differ. Approximate only; the recipe file does not say this."
extra={
 '001':[mix+" USDA non-oil share about 29 of 478 kcal.","Turmeric (USDA 55 mg Fe/100 g) gives 0.55 of 3.66 mg iron."],
 '002':[mix+" USDA non-oil share about 53 of 526 kcal.","Sodium total is null (lentil sodium is trace); 1558.09 mg is the known part only, about 519 mg per 1/3 share.","Cumin and turmeric give 2.4 of 11.3 mg iron from high US spice values, not verified for Indian spices."],
 '003':[mix+" USDA non-oil share about 55 of 494 kcal.","Cumin and turmeric give 2.43 of 4.93 mg iron (49%) from high US spice values, not verified for Indian spices; do not present the iron total as reliable.","CoFID edible proportion is 0.53 for cauliflower and 0.85 for potato: 300 g and 250 g are edible weights, not purchase weights."]}
os.makedirs(os.path.join(R,'approved_recipes'),exist_ok=True)
for n,e in extra.items():
    f='NV-REC-%s.json'%n
    d=json.load(open(os.path.join(R,'candidate_recipes',f),encoding='utf-8'))
    d['independent_checker']="Independent AI checker agent, 2026-12-14 (not a human or qualified nutrition reviewer)"
    d['review_status']="approved_for_synthetic_demonstration_not_allergy_cleared"
    d['check_record']={"date":"2026-12-14","method":"own extraction from raw source files (_scripts/check_*.py)","verified":verified,"caveats":e,"unknown":unk}
    with open(os.path.join(R,'approved_recipes',f),'x',encoding='utf-8') as o: json.dump(d,o,indent=1,ensure_ascii=False)
    print('wrote',f)
log="""# Independent check log, 2026-12-14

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
"""
open(os.path.join(R,'approved_recipes','check_log.md'),'x',encoding='utf-8').write(log)
