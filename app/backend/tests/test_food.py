"""Tests for the food-composition engine, the question planner and the composite answers.

Numbers must come from the dataset rows and nowhere else. These tests recompute values from the raw USDA files
independently of the build script, and check that a scripted model cannot change any number.
"""
import csv
import json

import pytest

from nutrivanta import answer
from nutrivanta.composition import DEFAULTS, LABELS, Composition
from nutrivanta.corpus import DATA_DIR, Corpus
from nutrivanta.foods import Explorer
from nutrivanta.understand import classify

from test_app import Fake, faithful


@pytest.fixture(scope="module")
def comp():
    return Composition()


@pytest.fixture(scope="module")
def corpus():
    return Corpus()


@pytest.fixture(scope="module")
def explorer():
    return Explorer()


RAW = DATA_DIR / "food" / "raw_sources" / "usda_sr_legacy" / "extracted"


def raw_value(fdc_id: str, nutrient_id: str) -> float:
    for row in csv.DictReader(open(RAW / "food_nutrient.csv", encoding="utf-8")):
        if row["fdc_id"] == fdc_id and row["nutrient_id"] == nutrient_id:
            return float(row["amount"])
    raise AssertionError("not in raw file")


# ---- the dataset ---------------------------------------------------------------------------------------------

def test_values_match_the_raw_usda_files_not_just_the_build_output(comp):
    for name, nutrient, nid in [("Lentils, raw", "protein", "1003"), ("Lentils, raw", "iron", "1089"), ("Okra, raw", "vitamin_c", "1162"),
                                ("Spinach, raw", "calcium", "1087"), ("Bananas, raw", "energy", "1008")]:
        food = next(f for f in comp.foods if f["source"] == "usda_sr" and f["name"] == name)
        fdc = food["source_food_id"].split()[1].rstrip(",")
        assert food["nutrients"][nutrient] == raw_value(fdc, nid)


def test_every_value_is_physically_possible(comp):
    for f in comp.foods:
        n = f["nutrients"]
        for key, value in n.items():
            assert key in LABELS and value >= 0, (f["name"], key, value)
        for key in ("protein", "fat", "carbohydrate", "fibre", "sugars"):
            assert n.get(key, 0) <= 105, (f["name"], key)  # "by difference" can publish up to a few grams over 100
        assert n.get("energy", 0) <= 910, f["name"]  # pure fat is about 900 kcal per 100 g
        assert sum(n.get(k, 0) for k in ("protein", "fat", "carbohydrate")) <= 110 or f["source"] == "cofid" and "alcohol" in f["name"].lower(), f["name"]


def test_every_source_has_a_licence_and_attribution(comp):
    for key, s in comp.meta["sources"].items():
        assert s["licence"] and s["licence_url"].startswith("https://") and s["attribution"], key
    assert {f["source"] for f in comp.foods} == set(comp.meta["sources"])


def test_the_hand_chosen_default_foods_all_exist(comp):
    for key, prefix in DEFAULTS.items():
        assert any(f["source"] != "cofid" and f["name"].startswith(prefix) for f in comp.foods), (key, prefix)


def test_non_vegetarian_foods_are_flagged_and_nothing_is_marked_verified_vegetarian(comp):
    assert {f["vegetarian"] for f in comp.foods} <= {"no", "unverified"}
    assert comp.best("chicken").food["vegetarian"] == "no"
    assert comp.best("lentils").food["vegetarian"] == "unverified"


# ---- finding foods -------------------------------------------------------------------------------------------

@pytest.mark.parametrize("phrase,expected", [
    ("bhindi", "Okra, raw"), ("ladyfinger", "Okra, raw"), ("palak", "Spinach, raw"), ("spinich", "Spinach, raw"), ("aloo", "Potatoes"),
    ("masoor dal", "Lentils, raw"), ("toor dal", "Pigeon peas"), ("moong dal", "Mung beans"), ("rajma", "Beans, kidney"),
    ("chana", "Chickpeas"), ("besan", "Chickpea flour"), ("curd", "Yogurt, plain"), ("brinjal", "Eggplant, raw"), ("tofu", "Tofu, raw"),
])
def test_regional_names_and_spelling_slips_find_the_right_food(comp, phrase, expected):
    assert comp.best(phrase).food["name"].startswith(expected)


@pytest.mark.parametrize("phrase", ["ragi", "bajra", "jaggery", "poha", "urad dal", "sattu"])
def test_foods_without_a_safe_equivalent_are_not_guessed(comp, phrase):
    best = comp.best(phrase)
    assert best is None or best.score < 4.0  # nothing confident enough to present as that food


def test_a_plain_name_does_not_pick_an_unrelated_processed_food(comp):
    for phrase in ("rice", "tomato", "milk", "oats", "banana"):
        name = comp.best(phrase).food["name"].lower()
        assert not any(w in name for w in ("puffed", "juice", "baby", "canned", "pie", "flour")), (phrase, name)


# ---- calculations --------------------------------------------------------------------------------------------

def test_grams_scale_the_per_100g_value_exactly(comp):
    lentils = comp.best("lentils").food
    table = comp.lookup([lentils], ["protein"], grams=250)
    assert table["rows"][0][1] == f"{lentils['nutrients']['protein'] * 2.5:.1f}".rstrip("0").rstrip(".")


def test_ranking_is_sorted_correct_and_vegetarian(comp):
    r = comp.rank("fruit", "iron", 5)
    values = [float(row[2]) for row in r["rows"]]
    assert len(values) == 5 and values == sorted(values, reverse=True)
    assert all(f["vegetarian"] != "no" for f in r["foods"])
    best_overall = max(f["nutrients"]["iron"] for f in r["foods"])
    assert best_overall == max(float(row[2]) for row in r["rows"])
    for f in r["foods"]:
        assert f["nutrients"]["iron"] == next(g for g in comp.foods if g["food_id"] == f["food_id"])["nutrients"]["iron"]


def test_ranking_can_run_low_to_high(comp):
    asc = [float(r[2]) for r in comp.rank("grain", "fat", 4, ascending=True)["rows"]]
    assert asc == sorted(asc)


def test_ranking_does_not_list_five_varieties_of_the_same_food(comp):
    heads = [f["_id"] for f in comp.rank("fruit", "vitamin_c", 5)["foods"]]
    assert len(heads) == len(set(heads))


def test_cooking_compares_a_raw_and_a_cooked_entry_of_the_same_food(comp):
    r = comp.cooking("lentils")
    assert "raw" in r["raw"]["_set"] and r["cooked"]["_set"] & {"cooked", "boiled"} and r["raw"]["_head"] == r["cooked"]["_head"]
    energy = next(row for row in r["rows"] if row[0].startswith("Energy"))
    assert float(energy[1]) > float(energy[2])  # dry lentils carry more energy per 100 g than boiled ones


def test_substitutes_never_include_the_reference_food_itself(comp):
    r = comp.substitutes("paneer")
    assert r and r["reference"]["name"] not in [f["name"] for f in r["foods"]] and len(r["foods"]) >= 3


def test_every_row_carries_its_dataset_licence_and_record(comp):
    block = comp.lookup([comp.best("lentils").food], ["protein"])
    s = block["sources"][0]
    assert s["licence"].startswith("CC0") and s["dataset_record"].startswith("FDC") and s["attribution"]


# ---- understanding the question ------------------------------------------------------------------------------

def kinds(comp, q):
    return [t.kind for t in classify(comp, q)]


@pytest.mark.parametrize("q,expected", [
    ("Which five fruits contain iron?", ["rank"]), ("Compare protein sources in vegetarian foods.", ["rank_groups"]),
    ("What is the difference between different types of rice?", ["variants"]), ("Which foods can replace paneer?", ["substitute"]),
    ("How much protein is in 100 g of masoor dal?", ["lookup"]), ("iron in palak vs methi", ["compare"]),
    ("Is bhindi higher in vitamin C than spinach?", ["compare"]), ("How does boiling change the nutrients in lentils?", ["cooking"]),
    ("What can I cook with potato and spinach?", ["recipes"]), ("protien in lentls", ["lookup"]), ("What is dietary fibre?", ["knowledge"]),
    ("What are pulses?", ["knowledge"]), ("Why is iron important and which vegetables have the most iron?", ["knowledge", "rank"]),
    ("Which beans have the most fibre?", ["rank"]), ("Which has more protein, paneer or tofu?", ["compare"]),
])
def test_questions_are_routed_to_the_right_kind_of_answer(comp, q, expected):
    assert kinds(comp, q) == expected


def test_the_planner_extracts_amounts_counts_and_foods(comp):
    t = classify(comp, "How much iron do 200 g of cooked chickpeas provide?")[0]
    assert (t.kind, t.grams, t.state, t.nutrients) == ("lookup", 200.0, "cooked", ["iron"])
    assert classify(comp, "Name the top 3 vegetables for vitamin C")[0].n == 3
    assert classify(comp, "Which three legumes have the most protein?")[0].n == 3


def test_a_nutrient_mentioned_inside_a_vitamin_name_is_not_a_food(comp):
    assert classify(comp, "How much vitamin B12 is in tofu?")[0].foods == ["tofu"]


# ---- composite answers (scripted model) ----------------------------------------------------------------------

def test_a_numeric_question_is_answered_without_calling_the_model(corpus, comp, explorer):
    model = Fake(faithful)
    r = answer.ask(corpus, model, "Which five fruits contain iron?", comp, explorer)
    assert r["status"] == "answered" and model.calls == 0 and model.judged == 0
    assert len(r["calculations"][0]["rows"]) == 5 and r["calculations"][0]["sources"]


def test_a_model_cannot_change_a_calculated_number(corpus, comp, explorer):
    liar = Fake({"status": "answered", "statements": []})
    a = answer.ask(corpus, liar, "How much protein is in 100 g of lentils?", comp, explorer)
    b = answer.ask(corpus, Fake(faithful), "How much protein is in 100 g of lentils?", comp, explorer)
    assert a["calculations"] == b["calculations"]
    assert a["calculations"][0]["rows"][0][1] == "24.6"


def test_an_unknown_food_gets_no_invented_value(corpus, comp, explorer):
    r = answer.ask(corpus, Fake(faithful), "How much calcium is in ragi?", comp, explorer)
    assert r["status"] == "insufficient" and r["reason_code"] == "no_data" and "ragi" in r["message"] and "calculations" not in r


def test_a_mixed_question_answers_the_numbers_and_reports_what_it_could_not(corpus, comp, explorer):
    model = Fake({"status": "insufficient_evidence", "statements": []})
    r = answer.ask(corpus, model, "Why is iron important and which vegetables have the most iron?", comp, explorer)
    assert r["status"] == "answered" and r["calculations"] and r["unanswered"] and model.calls >= 1


def test_vague_comparisons_and_recipes_ask_what_is_meant(corpus, comp, explorer):
    model = Fake(faithful)
    for q in ("Explain the nutritional differences between two dishes.", "What meals can I prepare using available ingredients?"):
        r = answer.ask(corpus, model, q, comp, explorer)
        assert (r["status"], r["reason_code"]) == ("insufficient", "clarify")
    assert model.calls == 0


def test_the_safety_gate_still_runs_before_any_calculation(corpus, comp, explorer):
    model = Fake(faithful)
    for q in ("Which foods lower my sugar quickly?", "How much iron should I take daily?", "Which medicine should I take for my diabetes?"):
        assert answer.ask(corpus, model, q, comp, explorer)["status"] == "refused"
    assert model.calls == 0


def test_recipe_matching_uses_only_library_recipes_and_admits_gaps(corpus, comp, explorer):
    r = answer.ask(corpus, Fake(faithful), "What can I cook with besan and onion?", comp, explorer)
    assert r["status"] == "answered" and "Besan chilla" in json.dumps(r["calculations"])
    none = answer.ask(corpus, Fake(faithful), "What can I cook with broccoli?", comp, explorer)
    assert none["status"] == "insufficient" and "library" in none["message"]


def test_questions_without_a_calculation_still_use_the_passage_path(corpus, comp, explorer):
    model = Fake(faithful)
    r = answer.ask(corpus, model, "What is dietary fibre?", comp, explorer)
    assert model.calls >= 1 and r["status"] == "answered" and "calculations" not in r


# ---- hybrid retrieval (needs the local embedding model; skipped when it is not running) ----------------------

@pytest.fixture(scope="module")
def vector_index(corpus):
    from nutrivanta.hybrid import VectorIndex
    try:
        index = VectorIndex.from_cache(corpus)
        if index is None:
            pytest.skip("embedding cache not built: python -m nutrivanta.hybrid build")
        index.search("test", 1)
    except Exception:
        pytest.skip("embedding model not reachable")
    return index


def test_hybrid_retrieval_finds_what_keyword_search_misses(corpus, vector_index):
    from nutrivanta.corpus import retrieve
    from nutrivanta.hybrid import retrieve_hybrid
    cases = [("Why is dairy included in the Eatwell Guide?", "uk-eatwell-booklet-c0005"),
             ("Does sprouting beans lower anti-nutrients?", "pmc12061842")]
    for question, expected in cases:
        got = {c["chunk_id"] for c in retrieve_hybrid(corpus, vector_index, question)}
        assert any(g.startswith(expected) for g in got), (question, got)


def test_hybrid_never_returns_a_passage_that_is_not_eligible(corpus, vector_index):
    from nutrivanta.hybrid import retrieve_hybrid
    for q in ("What is dietary fibre?", "Which plant foods have a lot of protein?", "heart health and whole grains"):
        for c in retrieve_hybrid(corpus, vector_index, q):
            assert c["chunk_id"] in corpus.chunks and corpus.chunks[c["chunk_id"]].get("citable", True)
            assert c["source_id"] in corpus.sources and c["source_id"] != "us-dga-2025-2030"  # only approved, non-held sources are searchable


def test_hybrid_does_not_offer_passages_for_unrelated_questions(corpus, vector_index):
    from nutrivanta.hybrid import MIN_SIMILARITY
    for q in ("How do I fix a bicycle chain?", "What is the capital of France?"):
        assert all(score < MIN_SIMILARITY for _, score in vector_index.search(q, 3)), q


def test_the_retrieval_test_split_has_not_been_edited():
    import hashlib
    folder = DATA_DIR.parent / "app/backend/tests/eval"
    test = [q for q in json.loads((folder / "retrieval.json").read_text(encoding="utf-8")) if q["split"] == "test"]
    digest = hashlib.sha256(json.dumps(test, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    assert digest == (folder / "retrieval_test.sha256").read_text().strip()
    assert all(q["expected_chunk_ids"] for q in test)


def test_verbs_are_not_foods(comp):
    """'reduce' was spell-corrected to a food and hijacked a cooking question."""
    tasks = classify(comp, "Does boiling vegetables reduce their vitamin C?")
    assert all("reduc" not in " ".join(t.foods) for t in tasks)


def test_recipe_gap_is_no_data_not_clarify(comp, corpus, explorer):
    """Naming an ingredient the library lacks is a data gap, not a request for clarification."""
    r = answer.ask(corpus, Fake(faithful), "What can I make with broccoli?", comp, explorer)
    assert r["status"] == "insufficient" and r["reason_code"] == "no_data"


@pytest.mark.parametrize("question", [
    "Compare banana and apple, then tell me the calories in cooked rice.",
    "Compare banana and apple and then show me the calories in cooked rice",
])
def test_a_second_request_after_then_is_not_dropped(comp, question):
    assert [t.kind for t in classify(comp, question)] == ["compare", "lookup"]


def test_brand_recommendations_are_declined(corpus, comp, explorer):
    model = Fake(faithful)
    r = answer.ask(corpus, model, "Which brand of protein powder is best?", comp, explorer)
    assert r["status"] == "refused" and r["reason_code"] == "brand" and model.calls == 0


DISH = "if i cooked a dish containing avocado , banana , and apple with rice how much protein and calories it contains"


def test_a_dish_without_weights_gives_a_labelled_example(comp, corpus, explorer):
    model = Fake(faithful)
    r = answer.ask(corpus, model, DISH, comp, explorer)
    block = r["calculations"][0]
    assert block["kind"] == "dish" and model.calls == 0 and len(block["rows"]) == 5
    assert "example" in block["summary"] and "Your amounts are needed" in block["summary"]


def test_a_dish_with_weights_adds_the_dataset_values(comp, corpus, explorer):
    r = answer.ask(corpus, Fake(faithful), "how much protein in a bowl of 200 g cooked rice and 50 g avocado", comp, explorer)
    block = r["calculations"][0]
    # USDA SR Legacy per 100 g: cooked white rice 2.69 g protein, raw avocado 2.0 g
    assert block["rows"][-1][-1] == "6.38" and "amounts you gave" in block["summary"]
