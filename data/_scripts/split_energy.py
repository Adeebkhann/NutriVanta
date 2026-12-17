"""Replace mixed-definition energy totals with per-dataset subtotals. Stdlib only."""
import json, pathlib
D=pathlib.Path(__file__).resolve().parents[1]
F={r['food_id']:r for r in map(json.loads,open(D/'food/normalised_records/approved.jsonl',encoding='utf-8'))}
for p in sorted((D/'recipes').glob('*_recipes/NV-REC-*.json')):
    r=json.loads(p.read_text(encoding='utf-8'))
    t=r.get('raw_ingredient_totals')
    if not t: continue
    e=t['values']['energy_kcal']; sub={}
    for fid,g in zip(r['ingredient_food_ids'],r['ingredient_quantities']):
        n=next(x for x in F[fid]['nutrients'] if x['nutrient_name']==e['source_nutrient_names'][fid])
        k='CoFID' if 'CoFID' in F[fid]['dataset_name'] else 'USDA'
        sub[k]=round(sub.get(k,0)+n['nutrient_value']*g/100,2)
    e.update(total=None,known_part_only=None,by_dataset=sub,not_combined_reason='CoFID and USDA derive energy differently and no conversion rule has been adopted')
    t['summation_rule']='Protein, fat, sodium, iron and calcium are added across datasets where units are identical; method differences are accepted and not converted. Energy, carbohydrate and fibre are not combined.'
    p.write_text(json.dumps(r,indent=1,ensure_ascii=False),encoding='utf-8')
    print(p.parent.name,p.name,sub)
with open(D/'recipes/approved_recipes/check_log.md','a',encoding='utf-8') as f:
    f.write('\n## Change after the check (2026-12-14, made by the builder, not the checker)\nCombined energy totals replaced by per-dataset subtotals, and the summation rule written into each record. Ingredient values are unchanged. Script: `_scripts/split_energy.py`.\n')
