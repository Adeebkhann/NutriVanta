import sys,os,json
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from check_extract import *
rows={r['food_id']:r for r in map(json.loads,open(F('normalised_records','approved.jsonl'),encoding='utf-8'))}
dsmap=lambda r:'cofid' if 'CoFID' in r['dataset_name'] else ('usda_foundation' if 'Foundation' in r['dataset_name'] else 'usda_sr_legacy')
sheets=cofid_sheets(['1.3 Proximates','1.4 Inorganics'])
P={x['A']:x for x in sheets['1.3 Proximates'][3:]}
I=sheets['1.4 Inorganics']
# inorganics rows are keyed by column A; verify by name too
Ik={x.get('A'):x for x in I[3:]}
CO={'Energy (kcal)':(P,'M'),'Protein':(P,'J'),'Fat':(P,'K'),'Sodium':(Ik,'H'),'Iron':(Ik,'M'),'Calcium':(Ik,'J')}
US={}
for ds in ('usda_foundation','usda_sr_legacy'):
    US[ds]=usda(ds,{r['original_source_id'] for r in rows.values() if dsmap(r)==ds})
der={}
for r in csv.DictReader(open(F('raw_sources','usda_sr_legacy','extracted','food_nutrient_derivation.csv'),encoding='utf-8-sig')): der[r['id']]=r['code']
W={'Energy':'e','Energy (kcal)':'e','Protein':'p','Fat':'f','Total lipid (fat)':'f','Sodium':'na','Sodium, Na':'na','Iron':'fe','Iron, Fe':'fe','Calcium':'ca','Calcium, Ca':'ca'}
UNIT={'e':'kcal','p':'g','f':'g','na':'mg','fe':'mg','ca':'mg'}
def raw(r):
    """return desc, {key:(value or status, unit, note)}"""
    ds=dsmap(r);i=r['original_source_id'];out={}
    if ds=='cofid':
        for name,(tab,col) in CO.items():
            x=tab.get(i); v=None if x is None else x.get(col)
            try: val=float(v)
            except (TypeError,ValueError): val={'Tr':'trace','N':'unquantified',None:'blank'}.get(v,v)
            out[W[name]]=(val,UNIT[W[name]],'')
        x=P[i]
        assert Ik[i]['B']==x['B']
        return x['B'],x.get('C'),x.get('F'),out
    foods,fn=US[ds]
    allv={}
    for n in fn[i]:
        if n['name']=='Energy' and n['unit']!='KCAL': continue
        nm=n['name']
        if nm.startswith('Energy'): allv[nm]=float(n['amount'])
        if nm in W:
            out[W[nm]]=(float(n['amount']),n['unit'].lower(),der.get(n.get('derivation_id'),n.get('derivation_id')))
    return foods[i]['description'],foods[i]['data_type'],allv,out
def norm_vals(r):
    o={}
    for n in r['nutrients']:
        if n['nutrient_name'] in W:
            o[W[n['nutrient_name']]]=(n['nutrient_value'] if n['missing_value_status']=='present' else n['missing_value_status'],n['nutrient_unit'].lower())
    return o
RAW={};print('== all approved rows vs raw (6 nutrients)')
errs=0
for fid,r in rows.items():
    d=raw(r);RAW[fid]=d;rv=d[3];nv=norm_vals(r);bad=[]
    for k in UNIT:
        a=rv.get(k);b=nv.get(k)
        if a is None and b is None: bad.append((k,'absent both'));continue
        if a is None or b is None:
            if not(a is None and isinstance(b[0],str)): bad.append((k,a,b))
            continue
        if isinstance(a[0],float)!=isinstance(b[0],(int,float)) or (isinstance(a[0],float) and abs(a[0]-b[0])>1e-9) or a[1]!=b[1]: bad.append((k,a,b))
    ds=dsmap(r)
    if ds!='cofid' and d[0]!=r['food_description']: bad.append(('desc',d[0],r['food_description']))
    if ds=='cofid' and d[0]!=r['food_description']: bad.append(('desc',d[0],r['food_description']))
    z=[k for k in rv if rv[k][2]=='Z']
    if bad: errs+=1
    print(fid,ds[:5],r['original_source_id'],'|',d[0],'|',{k:rv[k][0] for k in rv},'MISMATCH %s'%bad if bad else 'ok',('assumed-zero:%s'%z) if z else '')
print('rows with mismatch',errs,'of',len(rows))
for n in (1,2,3):
    rc=json.load(open(os.path.join(ROOT,'recipes','candidate_recipes','NV-REC-00%d.json'%n),encoding='utf-8'))
    print('\n==',rc['recipe_id'],rc['recipe_name'])
    ids=rc['ingredient_food_ids'];q=rc['ingredient_quantities']
    assert len(ids)==len(q)==len(rc['ingredients'])==len(rc['quantity_units']) and set(rc['quantity_units'])=={'g'}
    for name,fid,g in zip(rc['ingredients'],ids,q):
        d=RAW[fid];r=rows[fid]
        print(' ',fid,g,name,'| raw:',d[0],'|',d[1],'|',d[2],'|',r['match_classification'],r['diet_class'],'name_ok' if name==r['food_name'] else 'NAME DIFF '+r['food_name'],{k:(v[0],v[2]) for k,v in d[3].items()})
    print(' mass',sum(q),rc['raw_edible_weight']['total_g'],'salt',rc['salt_added'],'oil',rc['oil_added'])
    keys={'energy_kcal':'e','protein_g':'p','fat_g':'f','sodium_mg':'na','iron_mg':'fe','calcium_mg':'ca'}
    for lab,k in keys.items():
        tot=0;gaps=[];parts={}
        for fid,g in zip(ids,q):
            v=RAW[fid][3].get(k)
            if v is None or not isinstance(v[0],float): gaps.append((fid,None if v is None else v[0]));continue
            assert v[1]==UNIT[k]
            parts[fid]=v[0]*g/100;tot+=v[0]*g/100
        s=rc['raw_ingredient_totals']['values'][lab]
        stated=s['total'] if s['total'] is not None else s['known_part_only']
        ok=abs(stated-tot)<0.0051 and (s['total'] is None)==bool(gaps) and [(x['food_id'],x['status']) for x in s['gaps']]==gaps
        usda_share=sum(v for f,v in parts.items() if dsmap(rows[f])!='cofid')
        top=max(parts,key=parts.get)
        print('  %s recomputed %.4f stated %s %s gaps %s | usda part %.1f | top %s %.1f'%(lab,tot,stated,'OK' if ok else 'DIFF',gaps,usda_share,top,parts[top]))
    print('  per-serving sodium mg', round((rc['raw_ingredient_totals']['values']['sodium_mg']['total'] or rc['raw_ingredient_totals']['values']['sodium_mg']['known_part_only'])/int(rc['serving_definition'].split()[2])))
    for a,v in rc['allergen_status'].items():
        unk=[f for f in ids if rows[f]['allergens'][a]['value']=='unknown'];yes=[f for f in ids if rows[f]['allergens'][a]['value']=='yes']
        exp='yes' if yes else ('unknown' if unk else 'no')
        if exp!=v['status'] or unk!=v['unknown_from'] or yes!=v['yes_from']: print('  ALLERGEN DIFF',a,v,unk,yes)
    print('  allergens checked',list(rc['allergen_status']))
