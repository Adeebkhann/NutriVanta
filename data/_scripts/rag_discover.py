"""Lists CC BY 4.0 open-access review articles per topic from Europe PMC, then confirms the licence in PMC's own metadata.
Nothing is downloaded here. Run: python -X utf8 rag_discover.py > candidates.txt"""
import json, urllib.parse, urllib.request, time
TOPICS = {
 "cooking_retention": 'TITLE:(cooking OR boiling OR steaming OR "thermal processing" OR "household processing") AND TITLE:(nutrient OR nutrients OR vitamin OR vitamins OR retention OR antioxidant) AND TITLE:(vegetable OR vegetables OR legumes OR foods OR cereals)',
 "legume_processing": 'TITLE:(legumes OR pulses OR chickpea OR lentil OR beans) AND TITLE:(soaking OR sprouting OR germination OR fermentation OR cooking OR processing OR antinutritional OR digestibility)',
 "rice": 'TITLE:(rice) AND TITLE:(nutritional OR nutrient OR "glycemic index" OR "glycaemic index" OR brown OR parboiled OR varieties OR fibre OR bran)',
 "millets": 'TITLE:(millet OR millets OR sorghum OR "finger millet" OR "pearl millet") AND TITLE:(nutritional OR nutrient OR nutrition OR health OR food)',
 "iron_absorption": 'TITLE:("iron absorption" OR "iron bioavailability" OR "non-heme iron" OR "iron deficiency") AND TITLE:(plant OR vegetarian OR diet OR dietary OR food OR foods)',
 "calcium_plant": 'TITLE:(calcium) AND TITLE:(bioavailability OR plant OR vegan OR vegetarian OR dietary OR sources)',
 "protein_quality": 'TITLE:("protein quality" OR "plant protein" OR "plant proteins" OR "plant-based protein" OR PDCAAS OR DIAAS OR "amino acid")',
 "plant_milks": 'TITLE:("plant-based milk" OR "plant-based milks" OR "plant-based beverages" OR "plant-based dairy" OR "soy milk" OR "milk alternatives" OR "dairy alternatives")',
 "soy_foods": 'TITLE:(tofu OR tempeh OR paneer OR soybean OR "soy foods" OR "soy protein" OR natto)',
 "fruit_veg": 'TITLE:(fruit OR fruits OR vegetable OR vegetables) AND TITLE:("nutritional composition" OR "nutrient content" OR "bioactive compounds" OR vitamins OR "nutritional value" OR carotenoids)',
 "nuts_seeds": 'TITLE:(nuts OR seeds OR almonds OR walnuts OR flaxseed OR "chia seeds" OR peanuts) AND TITLE:(nutritional OR nutrient OR nutrition OR composition OR health)',
 "wholegrain_flour": 'TITLE:("whole grain" OR "whole grains" OR wholegrain OR "whole wheat" OR "refined grains" OR wheat OR flour) AND TITLE:(nutritional OR nutrient OR fibre OR fiber OR milling OR health)',
 "vegetarian_micronutrients": 'TITLE:(vegetarian OR vegan OR "plant-based") AND TITLE:(zinc OR "vitamin B12" OR iodine OR "omega-3" OR "vitamin D" OR micronutrients OR nutrients OR "nutritional adequacy")',
 "india_foods": 'TITLE:(India OR Indian) AND TITLE:(traditional OR dal OR pulses OR "dietary" OR "food" OR foods) AND TITLE:(nutritional OR nutrient OR nutrients OR nutrition OR diet)',
 "gi_foods": 'TITLE:("glycemic index" OR "glycaemic index" OR "glycemic load") AND TITLE:(foods OR food OR carbohydrate OR legumes OR rice OR fruits OR values)',
 "spices_herbs": 'TITLE:(spices OR herbs OR turmeric OR cumin OR coriander OR ginger OR fenugreek) AND TITLE:(nutritional OR nutrient OR nutrition OR composition OR "health benefits")',
 "food_processing": 'TITLE:("food processing" OR fortification OR "food fortification" OR canning OR freezing OR drying) AND TITLE:(nutrient OR nutrients OR vitamins OR nutritional OR retention OR content)',
}
def get(url):
    for attempt in range(2):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "edu-research-fetch/1.0"}), timeout=40).read()
        except Exception:
            time.sleep(3 * (attempt + 1))
    raise RuntimeError("failed: " + url[:80])
out = {}
for key, q in TOPICS.items():
    full = f'({q}) AND OPEN_ACCESS:y AND LICENSE:"cc by" AND FIRST_PDATE:[2014-01-01 TO 2026-12-31]'
    url = "https://www.ebi.ac.uk/europepmc/webservices/rest/search?" + urllib.parse.urlencode({"query": full, "format": "json", "pageSize": 10, "resultType": "lite"})
    try:
        res = json.loads(get(url))["resultList"]["result"]
    except Exception as e:
        print("# topic failed", key, e, flush=True); continue
    for r in res:
        pid = r.get("pmcid")
        if not pid or pid in out: continue
        try:
            meta = json.loads(get(f"https://pmc-oa-opendata.s3.amazonaws.com/{pid}.1/{pid}.1.json"))
        except Exception as e:
            continue
        if meta.get("license_code") != "CC BY" or meta.get("is_retracted"): continue
        out[pid] = dict(topic=key, year=r.get("pubYear"), title=r["title"], cited=r.get("citedByCount"))
        time.sleep(0.3)
    time.sleep(0.5)
for pid, v in out.items():
    print(pid, v["topic"], v["year"], v["cited"], v["title"][:110].replace("&lt;i&gt;","").replace("&lt;/i&gt;",""))
