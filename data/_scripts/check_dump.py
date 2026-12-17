import sys,os,json
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from check_extract import *
rows=[json.loads(l) for l in open(F('normalised_records','approved.jsonl'),encoding='utf-8')]
for r in rows:
    print(r['food_id'],r['dataset_name'].split(' - ')[-1][:10],r['original_source_id'],r['food_name'])
