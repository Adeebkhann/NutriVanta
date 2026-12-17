import sys,os,json,collections
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from check_extract import *
rows=[json.loads(l) for l in open(F('normalised_records','approved.jsonl'),encoding='utf-8')]
for r in rows:
    if r['original_source_id'] in ('2512381','2346396','13-839','11-896'):
        print(r['food_id'],r['match_classification'],r.get('match_reason'),[(n['nutrient_name'],n['nutrient_value'],n['missing_value_status']) for n in r['nutrients'] if 'nerg' in n['nutrient_name']])
for ds in ('usda_foundation','usda_sr_legacy'):
    ids={r['original_source_id'] for r in rows if r['dataset_name'].endswith('Foundation Foods' if ds=='usda_foundation' else 'SR Legacy')}
    foods,fn=usda(ds,ids)
    der={x['id']:(x['code'],x['description']) for x in csv.DictReader(open(F('raw_sources','usda_sr_legacy','extracted','food_nutrient_derivation.csv'),encoding='utf-8-sig'))}
    for i in ids:
        z=[n['name'] for n in fn[i] if 'ssumed zero' in der.get(n['derivation_id'],('',''))[1]]
        if z: print(ds,i,foods[i]['description'],'assumed-zero nutrients:',len(z),[x for x in z if x.split(',')[0] in('Protein','Sodium','Iron','Calcium','Energy','Total lipid (fat)','Fiber','Vitamin B-12','Carbohydrate')])
    if ds=='usda_foundation':
        for i in ('2512381','2346396'):
            print(i,[(n['name'],n['amount'],n['unit']) for n in fn[i] if 'nergy' in n['name']])
    if ds=='usda_sr_legacy':
        for i in ('171025','171016','172337'):
            print(i,[(n['name'],n['amount'],repr(n['derivation_id']),n['data_points']) for n in fn[i] if n['name'] in ('Sodium, Na','Iron, Fe','Calcium, Ca','Protein')])
s=cofid_sheets(['1.3 Proximates','1.4 Inorganics'])
for n,sh in s.items():
    for x in sh:
        if x.get('A') in ('13-839','11-896','13-657','13-517','13-489','13-512'): print(n,x['A'],x['B'],'| group',x.get('D'),'| footnote',x.get('G'),'| M',x.get('M'))
