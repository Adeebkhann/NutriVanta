"""Build candidates.jsonl, approved.jsonl, sources.json, rejected.json from the raw downloads.
Run: python -I -X utf8 build_food_records.py  (stdlib only; source files are read as data)."""
import csv, glob, hashlib, json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))  # -I drops the script dir
from xlsx_reader import load

ROOT = pathlib.Path(__file__).resolve().parent.parent / "food"
RAW = ROOT / "raw_sources"
RETRIEVED = "2026-12-14"
CC0 = "CC0 1.0 Universal (public domain dedication)"
OGL = "Open Government Licence v3.0 (except where otherwise stated)"
DL = "https://fdc.nal.usda.gov/download-datasets/"
COFID_PAGE = "https://www.gov.uk/government/publications/composition-of-foods-integrated-dataset-cofid"
DS = {
 "fo": ("usda_foundation", "USDA FoodData Central - Foundation Foods", "10/2026 (file dated 2026-10-29)",
        "https://fdc.nal.usda.gov/fdc-datasets/FoodData_Central_foundation_food_csv_2026-10-29.zip"),
 "sr": ("usda_sr_legacy", "USDA FoodData Central - SR Legacy", "04/2018",
        "https://fdc.nal.usda.gov/fdc-datasets/FoodData_Central_sr_legacy_food_csv_2018-04.zip"),
 "co": ("cofid", "McCance and Widdowson's Composition of Foods Integrated Dataset (CoFID)", "2021 (page last updated 19 March 2021)",
        "https://assets.publishing.service.gov.uk/media/60538b91e90e07527df82ae4/McCance_Widdowsons_Composition_of_Foods_Integrated_Dataset_2021..xlsx"),
}

def rows(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        yield from csv.DictReader(f)

# (name, aliases, source, source_id, classification, confidence, state, allergen_profile, diet, reason)
E, D, P, U = "exact", "defensible_limited", "proxy_only", "unusable"
S = []
def add(*a): S.append(a)
add("Basmati rice, white, raw",["basmati chawal"],"co","11-857",E,"medium","raw","dry","vegan","Same food and state (white basmati, raw); sampled from UK retail, not Indian market.")
add("Rice, white, long grain, raw",["chawal"],"fo","2512381",D,"medium","raw","dry","vegan","US unenriched long-grain; Indian table rice varieties (e.g. sona masuri, parboiled) differ.")
add("Whole wheat flour (atta)",["atta","gehun atta"],"fo","790085",D,"medium","raw","wheat","vegan","US whole wheat flour; Indian chakki atta differs in wheat type and milling.")
add("Whole wheat flour (atta) - UK brown chapati flour",["atta"],"co","11-895",P,"low","raw","wheat","vegan","'Brown' chapati flour; fibre is lower than CoFID wholemeal, so it is not established as whole-grain atta.")
add("Toor dal (split pigeon pea), raw",["arhar dal","tur dal"],"co","13-104",E,"medium","raw","dry","vegan","Split, dehulled pigeon pea. Literature-derived values (1991 supplement), not UK analysis or Indian sampling.")
add("Toor dal - USDA whole pigeon pea",["arhar"],"sr","172436",U,"high","raw","dry","vegan","Whole mature seed, not the split dehulled dal.")
add("Masoor dal (red lentil, split), raw",["lal masoor dal"],"co","13-657",E,"medium","raw","dry","vegan","Split red lentil, raw, as purchased (UK retail).")
add("Masoor dal - USDA generic lentils",["masoor"],"sr","172420",P,"high","raw","dry","vegan","Generic whole lentil; not the split red dal.")
add("Moong dal (split mung, dehulled), raw",["mung dal","yellow moong dal"],"co","13-098",E,"medium","raw","dry","vegan","Split beans without seed coat. Literature-derived values.")
add("Whole mung (green gram), raw",["sabut moong"],"co","13-096",E,"medium","raw","dry","vegan","Whole mung bean, raw. Literature-derived values.")
add("Urad dal (black gram, split, dehulled), raw",["dhuli urad dal"],"co","13-060",E,"medium","raw","dry","vegan","'Duhli' urad dahl, no seed coat. Literature-derived values.")
add("Urad whole (black gram), raw",["sabut urad"],"co","13-056",E,"medium","raw","dry","vegan","Whole urad gram, raw. Literature-derived values.")
add("Chana dal - Kabuli split chickpea",["chana dal"],"co","13-076",P,"high","raw","dry","vegan","Kabuli split chickpea; chana dal is split desi (Bengal gram).")
add("Chickpeas, Kabuli, whole, dried, raw",["kabuli chana","chole"],"co","13-074",E,"medium","raw","dry","vegan","Kabuli whole chickpea, raw. Does not represent kala (desi) chana.")
add("Chickpea flour (besan)",["besan","gram flour"],"co","11-896",D,"medium","raw","dry","vegan","UK retail gram flour; pulse type and roasting not stated.")
add("Kidney beans, red, dried, raw",["rajma"],"co","13-109",D,"medium","raw","dry","vegan","Red kidney bean; Indian rajma cultivars differ.")
add("Kidney beans - Foundation dry-matter record",["rajma"],"fo","747440",U,"high","dry matter basis (0% moisture)","dry","vegan","Reported on 0% moisture basis; not comparable with as-purchased food.")
add("Green peas, raw",["matar","hara matar"],"co","13-438",D,"medium","raw","fresh","vegan","Fresh shelled peas; UK varieties. Not dried peas.")
add("Oats, rolled",["jai"],"fo","2346396",D,"medium","raw","oats","vegan","US old-fashioned rolled oats.")
V = lambda n,al,src,i,why,conf="medium",cls=D: add(n,al,src,i,cls,conf,"raw","fresh","vegan",why)
V("Onion, red, raw",["pyaz"],"fo","790577","US red onion; Indian cultivars are smaller and more pungent.")
V("Tomato, raw",["tamatar"],"co","13-517","UK retail standard tomato; Indian cultivars differ.")
V("Potato, raw, flesh only",["aloo"],"co","13-489","UK old potatoes; cultivar and storage differ.")
V("Cauliflower, raw",["phool gobi"],"co","13-512","UK/imported cauliflower.")
V("Okra, raw",["bhindi","ladies finger"],"sr","169260","US okra.")
V("Aubergine, raw",["brinjal","baingan"],"sr","169228","US eggplant; Indian brinjal types vary widely.")
V("Cabbage, green, raw",["patta gobi","bandh gobi"],"co","13-510","UK green cabbage; Indian market cabbage is often a paler, tighter head.")
V("Carrot, raw",["gajar"],"co","13-496","UK orange carrot; does not represent Indian red (desi) carrot.")
V("Capsicum, green, raw",["shimla mirch"],"sr","170427","US sweet green pepper.")
V("Spinach, raw",["palak"],"sr","168462","US Spinacia oleracea; some Indian palak is a different leaf type (e.g. Beta vulgaris var. bengalensis).")
V("Fenugreek leaves, raw",["methi"],"co","13-243","Same leaf; old literature-derived values.","low")
V("Coriander leaves, raw",["hara dhania","cilantro"],"sr","169997","Same herb, US sample.")
V("Banana, raw",["kela"],"sr","173944","US (Cavendish-type) banana; Indian cultivars differ.")
V("Mango, ripe, raw",["aam"],"co","14-378","Imported mangoes in UK; Indian cultivars differ in sugar and carotene.")
V("Apple, eating, raw, with skin",["seb"],"co","14-319","UK/imported eating apples.")
V("Guava, raw",["amrood"],"sr","173044","US common guava.")
V("Papaya, ripe, raw",["papita"],"sr","169926","US-market papaya.")
V("Orange - stand-in for Indian santra",["santra","orange"],"sr","169097","Sweet orange; santra is a mandarin and mosambi a sweet lime.","medium",P)
add("Milk, cow, whole, pasteurised",["doodh"],"co","12-596",D,"medium","pasteurised","milk_fluid","dairy","UK standardised whole milk; Indian toned/full-cream milk grades differ.")
add("Milk, buffalo",["bhains ka doodh"],"sr","171280",D,"medium","raw/fluid","milk_fluid","dairy","Indian buffalo milk identity, but US-compiled values; fat varies strongly.")
add("Curd / yoghurt, plain, whole milk",["dahi","curd"],"sr","171284",D,"medium","fermented","dairy_proc","dairy","US yoghurt; home dahi differs in culture and milk solids.")
add("Paneer",["cottage cheese (Indian)"],"co","12-495",D,"medium","ready to use","dairy_proc","dairy","Genuine paneer record (UK retail); Indian paneer, often buffalo milk, differs in fat and moisture.")
add("Paneer - queso fresco stand-in",["paneer"],"sr","172223",U,"high","ready to use","dairy_proc","unknown","Different cheese (usually rennet set and salted); not paneer. Rennet source unknown.")
add("Ghee (butter ghee)",["desi ghee"],"co","17-640",D,"medium","processed","dairy_proc","dairy","UK retail and homemade butter ghee.")
add("Vanaspati - UK vegetable ghee stand-in",["vanaspati","dalda"],"co","12-502",P,"medium","processed","processed","unknown","UK vegetable-oil ghee; hydrogenation and fatty acids may not match Indian vanaspati.")
O = lambda n,al,i,al_p,why: add(n,al,"sr",i,D,"medium","processed (oil)",al_p,"vegan",why)
O("Groundnut oil",["moongphali tel"],"171410","oil_peanut","US salad/cooking peanut oil; refining level may differ.")
O("Mustard oil",["sarson tel"],"172337","oil_mustard","US record; Indian kachi ghani oil differs in processing and erucic acid.")
O("Sunflower oil (linoleic approx. 65%)",["surajmukhi tel"],"171025","processed","Fatty acid type of Indian retail oil unknown.")
O("Coconut oil",["nariyal tel"],"171412","oil_coconut","US record.")
O("Sesame oil",["til tel","gingelly oil"],"171016","oil_sesame","US refined-type record; cold-pressed oil differs.")
add("Salt, table",["namak"],"sr","173468",D,"medium","processed","processed","vegan","Plain table salt; Indian salt is commonly iodised and iron-fortified variants exist.")
add("Cumin seed",["jeera"],"sr","170923",E,"medium","dried","spice","vegan","Cuminum cyminum seed, dried.")
add("Turmeric, ground",["haldi"],"sr","172231",E,"medium","dried, ground","spice","vegan","Ground turmeric; curcumin and origin vary.")
add("Mustard seeds",["rai","sarson"],"co","13-839",D,"low","dried","spice_mustard","vegan","Species not stated (black/brown vs yellow); literature values.")
add("Mustard seed, ground (USDA)",["rai"],"sr","170929",P,"medium","dried, ground","spice_mustard","vegan","Ground form, species not stated; Indian tempering uses whole black/brown seed.")
add("Ginger root, raw",["adrak"],"sr","169231",E,"medium","raw","fresh","vegan","Raw ginger rhizome.")
add("Garlic, raw",["lahsun"],"sr","169230",D,"medium","raw","fresh","vegan","US garlic; Indian small-clove garlic differs in moisture.")
add("Green chilli, raw",["hari mirch"],"sr","170497",D,"low","raw","fresh","vegan","US hot green chilli; Indian cultivars differ widely.")
add("Peanuts, raw",["moongphali","groundnut"],"sr","172430",E,"medium","raw","peanut","vegan","Raw peanut, all types.")

ALL = ["gluten","milk","peanut","tree_nut","soy","sesame","mustard"]
NO_FRESH = "No: not an ingredient of this single fresh food (source description); cross-contact not assessed."
NO_MILK = "No: not an ingredient of plain milk (source description); cross-contact and additives not assessed."
UNK = "Unknown: not an inherent ingredient, but processed/dry commodity; cross-contact or additives not assessed."
def allergens(prof):
    base = ("no", NO_FRESH) if prof == "fresh" else ("no", NO_MILK) if prof == "milk_fluid" else ("unknown", UNK)
    a = {k: {"value": base[0], "evidence": base[1]} for k in ALL}
    def yes(k, why): a[k] = {"value": "yes", "evidence": why}
    if prof in ("milk_fluid","dairy_proc"): yes("milk","Food is milk or made from milk.")
    if prof == "wheat": yes("gluten","Made from wheat.")
    if prof == "oats": yes("gluten","Oats are listed among gluten-containing cereals in UK/EU labelling; wheat cross-contact also possible.")
    if prof in ("peanut","oil_peanut"): yes("peanut","Food is peanut or peanut oil (refining level not stated).")
    if prof in ("oil_mustard","spice_mustard"): yes("mustard","Food is mustard seed or mustard oil.")
    if prof == "oil_sesame": yes("sesame","Food is sesame oil.")
    if prof == "oil_coconut": a["tree_nut"] = {"value":"unknown","evidence":"Coconut's tree-nut status differs between labelling regimes."}
    return a

# ---- load sources
want = {k: {x[3] for x in S if x[2] == k} for k in DS}
usda = {}
for k in ("fo","sr"):
    d = RAW / DS[k][0] / "extracted"
    nut = {r["id"]:(r["name"],r["unit_name"]) for r in rows(d/"nutrient.csv")}
    food = {r["fdc_id"]:r for r in rows(d/"food.csv") if r["fdc_id"] in want[k]}
    deriv = {}
    if (d/"food_nutrient_derivation.csv").exists():
        deriv = {r["id"]:r["description"] for r in rows(d/"food_nutrient_derivation.csv")}
    fn = {}
    for r in rows(d/"food_nutrient.csv"):
        if r["fdc_id"] in want[k]:
            fn.setdefault(r["fdc_id"],{})[r["nutrient_id"]] = r
    usda[k] = (nut, food, fn, deriv)
x = load(glob.glob(str(RAW/"cofid"/"*.xlsx"))[0])
co = {s: {r.get("A"): r for r in x[s][3:]} for s in ("1.2 Factors","1.3 Proximates","1.4 Inorganics","1.5 Vitamins")}
head = {s: x[s][0] for s in co}

def num(t):
    return float(format(float(t), ".10g"))

def entry(name, unit, raw, deriv=None, absent=False):
    v, st = None, "present"
    if absent: st = "not_reported"
    else:
        t = (raw or "").strip()
        if t == "": st = "blank"
        elif t == "N": st = "present_not_quantified"
        elif t == "Tr": st = "trace"
        else: v = num(t)
    e = {"nutrient_name":name,"nutrient_value":v,"nutrient_unit":unit,"missing_value_status":st}
    if deriv: e["source_derivation"] = deriv
    return e

def usda_nutrients(k, fid):
    nut, _, fn, deriv = usda[k]
    have = fn.get(fid, {})
    out = []
    # (alternative definitions kept separate; first id is the placeholder when none is reported)
    for ids in (["1008","2047","2048"],["1003"],["1004"],["1005","1050"],["1079","2033"],["1093"],["1089"],["1087"],["1178"]):
        got = [i for i in ids if i in have]
        for i in got or ids[:1]:
            name, unit = nut[i]
            if i in have:
                r = have[i]
                out.append(entry(name, unit, r["amount"], deriv.get(r.get("derivation_id"))))
            else:
                out.append(entry(name, unit, None, absent=True))
    return out

def cofid_nutrients(code):
    out = []
    spec = [("1.3 Proximates","Energy (kcal)","kcal"),("1.3 Proximates","Protein","g"),("1.3 Proximates","Fat","g"),
            ("1.3 Proximates","Carbohydrate","g"),("1.3 Proximates","NSP","g"),("1.3 Proximates","AOAC fibre","g"),
            ("1.4 Inorganics","Sodium","mg"),("1.4 Inorganics","Iron","mg"),("1.4 Inorganics","Calcium","mg"),
            ("1.5 Vitamins","Vitamin B12","µg")]
    for sheet, label, unit in spec:
        cols = [c for c,h in head[sheet].items() if h.startswith(label + " (")]
        assert len(cols) == 1, (sheet, label, cols)
        r = co[sheet].get(code)
        out.append(entry(label, unit, r.get(cols[0]) if r else None, absent=r is None))
    return out

recs = []
for n,(name,al,k,sid,cls,conf,state,prof,diet,why) in enumerate(S,1):
    ds = DS[k]
    r = {"food_id":f"NV-FOOD-{n:03d}","food_name":name,"aliases":al,
         "original_source":"UK Government (Public Health England) / GOV.UK" if k=="co" else "USDA FoodData Central",
         "original_source_id":sid,"dataset_name":ds[1],"dataset_version":ds[2],"licence":OGL if k=="co" else CC0,
         "source_url":ds[3],"retrieval_date":RETRIEVED}
    if k == "co":
        p = co["1.3 Proximates"][sid]; f = co["1.2 Factors"].get(sid, {})
        r["food_description"] = p["B"]
        r["source_description_detail"] = p.get("C","")
        r["source_data_reference"] = p.get("F","")
        ep = [c for c,h in head["1.2 Factors"].items() if h.strip()=="Edible proportion"][0]
        edible = f.get(ep,"").strip()
        r["edible_portion"] = {"basis":"values per 100 g of food as described","edible_proportion":num(edible) if edible not in ("","N","Tr") else None,
                               "missing_value_status":"present" if edible not in ("","N","Tr") else "blank"}
        r["nutrients"] = cofid_nutrients(sid)
    else:
        r["food_description"] = usda[k][1][sid]["description"]
        r["edible_portion"] = {"basis":"values per 100 g edible portion","edible_proportion":None,"missing_value_status":"not_reported"}
        r["nutrients"] = usda_nutrients(k, sid)
    r.update({"nutrient_basis":"per 100 g","raw_or_cooked_state":state,"match_classification":cls,"match_reason":why,
              "confidence":conf,"diet_class":diet,"allergens":allergens(prof),"review_status":"awaiting_independent_check"})
    recs.append(r)

out = ROOT/"normalised_records"
def jl(name, rs):
    (out/name).write_text("".join(json.dumps(r,ensure_ascii=False)+"\n" for r in rs), encoding="utf-8")
jl("candidates.jsonl", recs)
jl("approved.jsonl", [r for r in recs if r["match_classification"] in (E,D)])

def meta(p):
    return {"path":p.relative_to(ROOT).as_posix(),"bytes":p.stat().st_size,"sha256":hashlib.sha256(p.read_bytes()).hexdigest()}
reg = ROOT/"source_registry"
API = "https://fdc.nal.usda.gov/api-guide/"
cc0q = ["USDA FoodData Central data are in the public domain and they are not copyrighted. They are published under CC0 1.0 Universal (CC0 1.0)",
        "No permission is needed for their use, but we request that users list FoodData Central as the source of the data, and when possible, notify us of the product that uses the data so we may better track how FDC is being used in the public domain."]
sources = []
for k,(folder,title,ver,url) in DS.items():
    s = {"dataset":folder,"dataset_name":title,"version":ver,"download_url":url,"landing_page":COFID_PAGE if k=="co" else DL,
         "retrieval_date":RETRIEVED,"licence":OGL if k=="co" else CC0,
         "files":[meta(p) for p in sorted((RAW/folder).rglob("*")) if p.is_file()]}
    if k == "co":
        s["licence_evidence"] = [
          {"url":COFID_PAGE,"quote":"All content is available under the Open Government Licence v3.0, except where otherwise stated"},
          {"url":"https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/","quote":"exploit the Information commercially and non-commercially for example, by combining it with other Information, or by including it in your own product or application."},
          {"url":"https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/","quote":"This licence does not cover:","note":"Listed exemptions include personal data, logos/crests, military insignia, 'third party rights the Information Provider is not authorised to license', patents/trade marks/design rights, identity documents."}]
        s["required_attribution"] = "Contains public sector information licensed under the Open Government Licence v3.0."
        s["open_issues"] = ["No dataset-specific exception found on the publication page or in the user guide text search; many rows cite third-party literature (e.g. FAO, USDA), so third-party rights per row are not independently cleared."]
    else:
        s["licence_evidence"] = [{"url":API,"quote":q} for q in cc0q]
        s["requested_citation"] = "U.S. Department of Agriculture, Agricultural Research Service. FoodData Central. fdc.nal.usda.gov."
    sources.append(s)
(reg/"sources.json").write_text(json.dumps(sources,indent=2,ensure_ascii=False),encoding="utf-8")
rej = [{"food_id":r["food_id"],"food_name":r["food_name"],"original_source_id":r["original_source_id"],"dataset_name":r["dataset_name"],
        "match_classification":r["match_classification"],"reason":r["match_reason"]} for r in recs if r["match_classification"] in (P,U)]
rej.append({"source":"https://github.com/rdkcentral/Katori","checked":RETRIEVED,"reason":"HTTP 404 (web and API); no such repository visible publicly. Nothing imported."})
rej.append({"source":"https://getkatori.com/data and https://github.com/Vshivam01/indian-food-nutrition-dataset","checked":RETRIEVED,"reason":"Possible namesake, not confirmed as the intended source. Recipe estimates, not ingredient composition; CC BY 4.0 covers the published dataset, not the gram recipes on dish pages. Nothing imported."})
rej.append({"source":"CoFID_oldFoods.xlsx","reason":"Not downloaded: publisher says these foods were not reviewed or validated in later updates."})
(reg/"rejected.json").write_text(json.dumps(rej,indent=2,ensure_ascii=False),encoding="utf-8")
from collections import Counter
print(len(recs), Counter(r["match_classification"] for r in recs))
for r in recs:
    n = {}
    for e in r["nutrients"]:
        n.setdefault(e["nutrient_name"], e["nutrient_value"] if e["missing_value_status"]=="present" else e["missing_value_status"][:5])
    print(r["food_id"], r["original_source_id"], r["food_description"][:45], "|", " ".join(f"{k[:5]}={v}" for k,v in n.items()))
st = Counter(e["missing_value_status"] for r in recs if r["match_classification"] in (E,D) for e in r["nutrients"]); print(st)
print("assumed zero:", sum(1 for r in recs for e in r["nutrients"] if "ssumed zero" in e.get("source_derivation","")))
