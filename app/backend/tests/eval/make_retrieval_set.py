"""Builds retrieval.json: questions plus the passages that contain the answer.

"Contains the answer" is defined here by a plain text pattern over named documents, found by reading the raw chunk files.
The retrieval code is never used to choose gold passages. Run once; the test split is then locked by retrieval_test.sha256.
"""
import glob, hashlib, json, re
from pathlib import Path

CHUNKS = Path(__file__).resolve().parents[4] / "data" / "rag" / "chunks"
# (id, split, question, [documents], pattern, style)
Q = [
 ("R01","dev","Does boiling vegetables reduce their vitamin C?",["pmc8791706"],r"vitamin C.{0,120}(boil|steam|cook)|(boil|steam|cook).{0,120}vitamin C","plain"),
 ("R02","test","How much vitamin C is lost when green leafy vegetables are steamed?",["pmc8791706"],r"(reduction|loss|losses|lost).{0,80}vitamin C|vitamin C.{0,80}(reduction|loss|losses|lost)","plain"),
 ("R03","dev","Which minerals do vegetables keep after being cooked at home?",["pmc11820475"],r"(retention|retained).{0,100}(mineral|K,|Fe|Zn)|mineral.{0,100}retention","paraphrase"),
 ("R04","test","Is steaming or microwaving better for keeping minerals in potatoes?",["pmc11820475"],r"[Pp]otato.{0,160}(steaming|microwave)|(steaming|microwave).{0,160}[Pp]otato","plain"),
 ("R05","dev","Does soaking and sprouting pulses lower anti-nutrients?",["pmc12061842"],r"germination.{0,160}(phytic|trypsin|saponin|tannin|antinutri)","paraphrase"),
 ("R06","test","What happens to phytic acid in chickpeas when they sprout?",["pmc12061842"],r"phytic acid.{0,200}chickpea|chickpea.{0,200}phytic acid","plain"),
 ("R07","dev","Do different kinds of lentils differ in protein and fibre?",["pmc13512426"],r"(red|green|brown|black|yellow).{0,60}lentil.{0,200}(protein|fib)","paraphrase"),
 ("R08","test","Does cooking change the fibre in red lentils?",["pmc13512426"],r"(cooked|cooking).{0,150}(fiber|fibre)|(fiber|fibre).{0,150}cooked","plain"),
 ("R09","dev","Are millets rich in calcium and iron?",["pmc12932221","pmc13246393","pmc13763196","pmc13536604"],r"millet.{0,200}(calcium|iron)|(calcium|iron).{0,200}millet","plain"),
 ("R10","test","How can the anti-nutrients in millets be reduced?",["pmc12932221","pmc12730047"],r"(soaking|germination|fermentation|malting|roasting).{0,200}(antinutri|phytate|phytic|tannin)|(antinutri|phytate|phytic|tannin).{0,200}(soaking|germination|fermentation|malting)","paraphrase"),
 ("R11","dev","How does vitamin C help the body take up iron from plant foods?",["pmc11352176","pmc9564482","pmc12189169"],r"(vitamin C|ascorbic acid).{0,200}(non-heme|nonheme|iron absorption|ferric)|(non-heme|iron absorption).{0,200}(vitamin C|ascorbic)","paraphrase"),
 ("R12","test","Do vegans absorb more non-heme iron over time?",["pmc12189169"],r"(vegan).{0,200}(adapt|absorption)|(adapt).{0,200}(vegan)","plain"),
 ("R13","dev","How do soy, almond and oat drinks compare with cow's milk for protein?",["pmc12861291","pmc12968081","pmc13338838"],r"(soy|almond|oat).{0,200}(protein)|protein.{0,200}(soy|almond|oat)","plain"),
 ("R14","test","Which nutrients might fall short if dairy is replaced with plant-based drinks?",["pmc13734843","pmc12102094"],r"(replac|substitut).{0,200}(iodine|calcium|vitamin B12|riboflavin|protein)|(iodine|calcium|B12|riboflavin).{0,200}(replac|substitut)","paraphrase"),
 ("R15","dev","Is brown rice more nutritious than white rice?",["pmc10418706"],r"(brown rice).{0,200}(white rice)|(white rice).{0,200}(brown rice)","plain"),
 ("R16","test","What does parboiling do to the glycaemic response to rice?",["pmc12155248"],r"parboiled.{0,200}(glucose|glycem|glycaem|insulin)","paraphrase"),
 ("R17","dev","Which grains and legumes have a lower glycaemic index?",["pmc12691718"],r"(legume|pulse|lentil|chickpea|barley|oat).{0,200}(low|lower).{0,80}(glycemic|GI)|(low|lower).{0,80}(glycemic|GI).{0,200}(legume|pulse|lentil|chickpea|barley|oat)","paraphrase"),
 ("R18","test","What is tempeh and how is it made?",["pmc13066425"],r"[Tt]empeh.{0,200}(ferment|Rhizopus|soybean)","plain"),
 ("R19","dev","Are lentil and chickpea proteins good quality?",["pmc13770633","pmc13702649"],r"(lentil|chickpea).{0,200}(protein quality|digestib|amino acid|PDCAAS|DIAAS)","plain"),
 ("R20","test","Do vegetarians get enough iodine?",["pmc12094987"],r"(vegetarian|vegan).{0,200}iodine|iodine.{0,200}(vegetarian|vegan)","plain"),
 ("R21","dev","Which foods give vegetarians and vegans their protein and micronutrients?",["pmc12971779"],r"(food sources|main sources|contributed|contribution).{0,200}(protein|iron|zinc|calcium|vitamin)","paraphrase"),
 ("R22","test","How do vitamin B12 and folate levels compare between vegetarian and meat-eating women?",["pmc13661663"],r"(B12|folate).{0,200}(vegetarian|omnivore)|(vegetarian|omnivore).{0,200}(B12|folate)","plain"),
 ("R23","dev","Do older vegetarians and vegans eat enough protein?",["pmc13814741"],r"(vegetarian|vegan).{0,200}(protein)|protein.{0,200}(vegetarian|vegan)","plain"),
 ("R24","test","What nutrients do hemp seeds contain?",["pmc12540152"],r"hemp.{0,200}(protein|fat|fibre|fiber|mineral|omega|linoleic)","plain"),
 ("R25","dev","How does roasting change the nutrients in almonds?",["pmc13298565"],r"(roast|thermal|heat).{0,200}(almond).{0,200}(nutri|fat|protein|vitamin|tocopherol)|(almond).{0,200}(roast).{0,200}(fat|protein|vitamin|tocopherol|nutri)","paraphrase"),
 ("R26","test","What does fermenting legumes do to their nutrients?",["pmc13409413"],r"ferment.{0,200}(nutrient|bioaccessib|antinutri|protein|digestib)","plain"),
 ("R27","dev","What is the nutrient composition of pearl millet?",["pmc13763196"],r"pearl millet.{0,200}(protein|fat|fibre|fiber|mineral|iron|zinc|calcium)","plain"),
 ("R28","test","Why is the whole grain better than the refined grain?",["pmc10989233","uk-eatwell-booklet","pmc10619389"],r"(whole ?grain|wholegrain).{0,200}(refined|fibre|fiber|bran)","paraphrase"),
 ("R29","dev","What is soluble fibre good for?",["pmc10619389"],r"soluble.{0,200}(fib|gel|cholesterol|glucose)","plain"),
 ("R30","test","Which pulses are suggested as part of an everyday healthy diet?",["uk-eatwell-booklet","pmc10989235"],r"(beans|pulses|lentils).{0,160}(every|daily|portion|healthy|sustainable)","paraphrase"),
 ("R31","dev","Why is iron deficiency common in India?",["pmc8537570"],r"(iron deficiency|anaemia|anemia).{0,200}(India|diet|vegetarian)","plain"),
 ("R32","test","Can plant foods supply enough vitamin B12?",["pmc5188422","pmc13661663"],r"(plant|vegetable|vegetarian).{0,200}(B12|cobalamin)|(B12|cobalamin).{0,200}(plant|vegetarian)","paraphrase"),
 ("R33","dev","What does a food label's serving size tell me?",["us-fda-nutrition-label"],r"serving size","plain"),
 ("R34","test","How do I know if a food has a lot of a nutrient on the label?",["us-fda-nutrition-label"],r"(5%|20%).{0,200}(DV|Daily Value)","paraphrase"),
 ("R35","dev","What is the difference between heme and non-heme iron absorption?",["pmc10870973"],r"heme","plain"),
 ("R36","test","Which amino acids are low in cereals and legumes?",["pmc10417564","pmc10989235"],r"(limiting|limited|low|lacking).{0,100}(lysine|methionine|cysteine|tryptophan)|(lysine|methionine|cysteine|tryptophan).{0,100}(limiting|limited|low)","paraphrase"),
 ("R37","dev","Do germinated brown rice grains have more bioactive compounds?",["pmc13443118"],r"germinated brown rice.{0,200}(GABA|bioactive|phenolic|fiber|fibre|nutri)","plain"),
 ("R38","test","What colours of rice are called pigmented rice and what do they contain?",["pmc12683476"],r"(pigmented|black|red|purple).{0,100}rice.{0,200}(anthocyanin|phenolic|antioxidant|fibre|fiber|mineral)","plain"),
 ("R39","dev","Are fermented millet foods more nutritious?",["pmc12730047","pmc12932221"],r"ferment.{0,200}(millet|nutri|bioavail)","plain"),
 ("R40","test","What are plant-based milk alternatives made from?",["pmc12968081","pmc12861291","pmc13338838"],r"(soy|oat|almond|rice|coconut|pea).{0,100}(milk|beverage|drink).{0,150}(made|produced|derived|extract|prepared)","plain"),
 ("R41","dev","Is dal healthy to eat every day?",["pmc10989235","pmc13512426","uk-eatwell-booklet"],r"(pulses|legumes|lentils|beans).{0,200}(every day|daily|regular consumption|intake)","indirect"),
 ("R42","test","Will chana lose protein when cooked?",["pmc13512426","pmc12061842","pmc13409413"],r"(chickpea|lentil|legume).{0,200}(cooked|cooking).{0,200}protein|protein.{0,200}(cooked|cooking).{0,200}(chickpea|lentil)","indirect"),
 ("R43","dev","What can replace milk in tea or cereal?",["pmc12861291","pmc12968081","pmc13338838"],r"(alternative|substitute|replace).{0,200}(milk|dairy)","indirect"),
 ("R44","test","Which food has more fibre, whole wheat roti or maida?",["pmc10989233","pmc10619389"],r"(whole.?grain|wholemeal|whole wheat).{0,200}(refined).{0,200}(fib)|(refined).{0,200}(whole.?grain).{0,200}(fib)|(bran).{0,100}(fib)","indirect"),
 ("R45","dev","Do sprouts have less phytate than dry beans?",["pmc12061842"],r"germination.{0,200}(phytic|phytate)","indirect"),
 ("R46","test","Is it fine to rely on soya for protein?",["pmc10989235","pmc13702649","pmc10417564"],r"[Ss]oy.{0,300}(protein)","indirect"),
 ("R47","dev","What's the best way to cook greens so they keep their nutrients?",["pmc8791706","pmc11820475","pmc13585253","pmc9069990"],r"(steaming|boiling|stir.?fry|microwave|cooking method).{0,200}(retain|retention|loss|antioxidant|vitamin)","indirect"),
 ("R48","test","Why do some people say rice raises blood sugar fast?",["pmc12155248","pmc12691718","pmc10418706"],r"(rice).{0,200}(glycemic|glycaemic|blood glucose|postprandial)","indirect"),
 ("R49","dev","How much fibre should adults eat and where does it come from?",["pmc10619389","uk-eatwell-booklet"],r"(fibre|fiber).{0,200}(g per day|g/day|grams|recommend|intake)","plain"),
 ("R50","test","What do whole grains add to a vegetarian diet?",["pmc10989233","pmc13163209"],r"(whole.?grain|cereal).{0,200}(vegetarian|plant-based)|(vegetarian|plant-based).{0,200}(whole.?grain|cereal)","indirect"),
 ("R51","dev","What are antinutrients in beans and how are they removed?",["pmc12061842","pmc13409413","pmc10989235"],r"antinutri.{0,200}(soaking|cooking|germination|fermentation|reduce|removed)","plain"),
 ("R52","test","Is yoghurt a good source of calcium compared with plant-based alternatives?",["pmc13099306","pmc12102094","pmc13734843"],r"calcium.{0,300}(dairy|yogurt|yoghurt|milk)","indirect"),
 ("R53","dev","Which vegetables lose the most minerals when boiled?",["pmc11820475"],r"(spinach|chard|eggplant|carrot|potato|bean|zucchini|cauliflower).{0,200}(boil|loss|retention)","paraphrase"),
 ("R54","test","Do beans give vegetarians enough zinc and iron?",["pmc10870973","pmc13163209","pmc12971779","pmc10989235"],r"(legume|pulse|bean|lentil).{0,200}(zinc|iron)|(zinc|iron).{0,200}(legume|pulse|bean|lentil)","indirect"),
 ("R55","dev","What is the role of tempeh and natto in a plant-based diet?",["pmc13066425","pmc5188422"],r"(tempeh|natto)","plain"),
 ("R56","test","Can eating nuts and seeds help me get omega-3?",["pmc12540152","pmc13163209"],r"(seed|nut|flax|hemp|walnut).{0,200}(omega-3|alpha-linolenic|ALA|polyunsaturated)","indirect"),
 ("R57","dev","Do kids need special millet foods?",["pmc12540089"],r"(millet).{0,200}(child|infant|toddler|feeding)","plain"),
 ("R58","test","How do ultra-processed foods affect what Indians eat?",["pmc10755415"],r"ultra-?processed.{0,200}(India|energy|sugar|intake)","plain"),
 ("R59","dev","Are processed or ready-made foods lower in nutrients than home cooked?",["pmc13414597","pmc10755415"],r"(processed|ultra-?processed).{0,200}(nutrient|fibre|fiber|micronutrient|quality)","indirect"),
 ("R60","test","Which plant foods have a lot of protein per serving?",["pmc10417564","pmc10989235","pmc13702649","pmc13770633"],r"(legume|pulse|soy|lentil|chickpea|seed|nut).{0,200}(high|rich|good).{0,100}protein|protein.{0,100}(content|source).{0,200}(legume|pulse|soy|lentil)","indirect"),
]
out = []
for qid, split, q, docs, pat, style in Q:
    rx = re.compile(pat, re.S)
    gold = []
    for d in docs:
        for line in (CHUNKS / f"{d}.jsonl").read_text(encoding="utf-8").splitlines():
            r = json.loads(line)
            if r.get("citable", True) and rx.search(r["original_text"]):
                gold.append(r["chunk_id"])
    out.append({"id": qid, "split": split, "style": style, "question": q, "documents": docs, "pattern": pat, "expected_chunk_ids": gold})
Path(__file__).with_name("retrieval.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
empty = [o["id"] for o in out if not o["expected_chunk_ids"]]
print("questions", len(out), "no gold:", empty, "gold sizes", sorted(len(o["expected_chunk_ids"]) for o in out)[:5], "...", sorted(len(o["expected_chunk_ids"]) for o in out)[-5:])
