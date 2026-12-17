"""Builds candidate and first-three recipe records from approved food records. Stdlib only."""
import json, pathlib
D = pathlib.Path(__file__).resolve().parents[1]
F = {r['food_id'][-3:]: r for r in map(json.loads, open(D/'food/normalised_records/approved.jsonl', encoding='utf-8'))}
AL = ['gluten','milk','peanut','tree_nut','soy','sesame','mustard']
AUTHOR = 'Original demonstration recipe drafted by Claude Code (AI) for NutriVanta, 2026-12-14'
# id, name, servings, water_ml, [(food, grams)], method
R = [
 ('001','Besan chilla',2,150,[('015',100),('020',50),('021',50),('031',10),('057',5),('052',1),('050',2),('047',10)],'Whisk besan with water, stir in chopped vegetables, turmeric and salt. Cook thin rounds on an oiled pan, both sides, until cooked through.'),
 ('002','Masoor dal',3,600,[('007',120),('020',60),('021',80),('056',6),('055',5),('051',2),('052',2),('050',4),('047',10)],'Rinse dal; simmer with turmeric and water until soft. Fry cumin, onion, garlic, ginger and tomato in oil; add to dal with salt.'),
 ('003','Aloo gobi',3,60,[('022',250),('023',300),('020',80),('021',80),('055',8),('051',2),('052',2),('050',4),('047',15)],'Fry cumin, onion and ginger in oil. Add potato, cauliflower, tomato, turmeric, salt and water; cover and cook until tender.'),
 ('004','Jeera rice',3,360,[('001',180),('051',3),('050',3),('047',10)],'Fry cumin in oil, add rinsed rice, salt and water; cover and cook until done.'),
 ('005','Chapati',3,125,[('003',200),('050',2)],'Knead flour, salt and water into dough; rest, roll and cook on a hot pan.'),
 ('006','Chana masala',4,800,[('014',200),('020',100),('021',150),('055',8),('056',8),('051',3),('052',2),('050',6),('047',15)],'Soak chickpeas; cook fully in water. Simmer with fried onion, tomato and spices.'),
 ('007','Rajma',4,800,[('016',200),('020',100),('021',150),('055',8),('056',8),('051',3),('052',2),('050',6),('047',15)],'Soak kidney beans, discard soak water, boil hard until fully soft. Simmer with fried onion, tomato and spices. Undercooked kidney beans are unsafe; this instruction needs a sourced check.'),
 ('008','Palak paneer',3,100,[('029',300),('041',200),('020',80),('021',80),('056',8),('051',2),('050',3),('047',10)],'Wilt and blend spinach; simmer with fried aromatics; fold in paneer.'),
 ('009','Bhindi masala',3,0,[('024',400),('020',80),('021',60),('051',2),('052',1),('050',3),('047',15)],'Fry cumin and onion, add sliced okra, tomato, turmeric and salt; cook until tender.'),
 ('010','Baingan bharta',3,0,[('025',500),('020',80),('021',100),('056',8),('057',5),('050',3),('047',15)],'Roast aubergine, peel and mash; fry with onion, garlic, chilli and tomato.'),
 ('011','Curd rice',2,300,[('001',120),('040',200),('031',5),('050',2)],'Cook rice in water, cool, mix with curd and salt; top with coriander.'),
 ('012','Vegetable oats upma',2,200,[('019',80),('020',50),('027',50),('018',40),('057',3),('051',2),('050',2),('047',10)],'Toast oats; fry cumin, onion, chilli and vegetables; add water and oats; cook until thick.'),
]
def allergens(ids):
    out={}
    for a in AL:
        v={F[i]['food_id']: F[i]['allergens'][a]['value'] for i in ids}
        s='yes' if 'yes' in v.values() else 'unknown' if 'unknown' in v.values() else 'no'
        out[a]={'status':s,'yes_from':[k for k,x in v.items() if x=='yes'],'unknown_from':[k for k,x in v.items() if x=='unknown']}
    return out
# Summation rule: identical units only. Carbohydrate and fibre are never summed across datasets.
SUM={'protein_g':['Protein'],'fat_g':['Fat','Total lipid (fat)'],'sodium_mg':['Sodium','Sodium, Na'],'iron_mg':['Iron','Iron, Fe'],'calcium_mg':['Calcium','Calcium, Ca'],
     'energy_kcal':['Energy (kcal)','Energy','Energy (Atwater General Factors)']}
def totals(items):
    out={}
    for key,names in SUM.items():
        total=0.0; gaps=[]; used={}
        for i,g in items:
            n=next((x for want in names for x in F[i]['nutrients'] if x['nutrient_name']==want),None)
            if n is None or n['nutrient_value'] is None:
                gaps.append({'food_id':F[i]['food_id'],'status':n['missing_value_status'] if n else 'not_reported'})
            else:
                total+=n['nutrient_value']*g/100; used[F[i]['food_id']]=n['nutrient_name']
        out[key]={'total':round(total,2) if not gaps else None,'known_part_only':None if not gaps else round(total,2),'gaps':gaps,'source_nutrient_names':used}
    return out
def record(rid,name,serv,water,items,method,checked):
    ids=[i for i,_ in items]; diet={F[i]['diet_class'] for i in ids}
    r={'recipe_id':'NV-REC-'+rid,'recipe_name':name,'recipe_source':'original_demonstration','recipe_source_id':None,
       'licence':'NutriVanta project content; no third-party recipe copied. Ingredient data: see food records (CoFID OGL v3.0 / USDA CC0).',
       'recipe_version':'0.1',
       'ingredients':[F[i]['food_name'] for i in ids],'ingredient_food_ids':[F[i]['food_id'] for i in ids],
       'ingredient_quantities':[g for _,g in items],'quantity_units':['g']*len(items),
       'raw_edible_weight':{'total_g':sum(g for _,g in items),'note':'Authored input weights of the edible part. Excludes water. Not weighed in a kitchen.'},
       'preparation_method':method,'cooking_notes':'Not cooked or tested.',
       'water_added':{'ml':water,'measured':False},'oil_added':{'g':sum(g for i,g in items if i in('045','046','047','048','049'))},
       'salt_added':{'g':sum(g for i,g in items if i=='050')},'final_yield_if_measured':None,
       'serving_definition':f'1 of {serv} equal shares of the batch (authored; no gram portion or household measure claimed)',
       'dietary_tags':['vegetarian']+([] if 'dairy' in diet else ['vegan']) if diet<={'vegan','dairy'} else ['unknown'],
       'allergen_status':allergens(ids),
       'missing_data_status':['cooked yield not measured','no nutrient retention factors','cross-contact not assessed','onion/garlic and other observance rules not assessed'],
       'author':AUTHOR,'independent_checker':None,'review_status':'awaiting_independent_check' if checked else 'candidate_not_checked'}
    if checked:
        r['raw_ingredient_totals']={'basis':'sum of raw input ingredients for the whole batch; NOT a cooked-dish or per-portion measurement','values':totals(items),
            'not_computed':{'carbohydrate':'CoFID and USDA definitions differ','fibre':'NSP/AOAC methods differ between datasets','vitamin_b12':'unreported for several ingredients'}}
    return r
for rid,name,serv,water,items,method in R:
    r=record(rid,name,serv,water,items,method,int(rid)<=3)
    (D/f'recipes/candidate_recipes/NV-REC-{rid}.json').write_text(json.dumps(r,indent=1,ensure_ascii=False),encoding='utf-8')
json.dump({'sources':[{'recipe_source':'original_demonstration','author':AUTHOR,'external_recipes_used':0}],'rejected':[{'name':'Katori (rdkcentral/Katori)','reason':'URL returns 404'},{'name':'getkatori.com namesake','reason':'No gram quantities in CSV, no licence file in mirror, terms restrict extraction, provenance not verifiable'}]},
    open(D/'recipes/source_registry/sources.json','w',encoding='utf-8'),indent=1)
for i in ('001','002','003'):
    r=json.load(open(D/f'recipes/candidate_recipes/NV-REC-{i}.json',encoding='utf-8'))
    print(r['recipe_name'],{k:(v['total'],v['known_part_only']) for k,v in r['raw_ingredient_totals']['values'].items()},{k:v['status'] for k,v in r['allergen_status'].items()},r['dietary_tags'])
