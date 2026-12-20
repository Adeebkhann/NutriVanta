"""Estimated nutrition per serving for a library recipe.

All or nothing: if any ingredient that matters cannot be turned into grams and matched to a named food record, there is
no estimate. Weights come from the portion data of the food tables. Values are raw-ingredient sums: cooking losses, oil
absorption and discarded liquid are not modelled.
"""
from __future__ import annotations

import re

from .composition import Composition

NUTRIENTS = ("energy", "protein", "carbohydrate", "fat", "fibre", "iron", "calcium", "sugars", "saturated_fat", "sodium")
UNITS = ("Energy (kcal)", "Protein (g)", "Carbohydrate (g)", "Fat (g)", "Fibre (g)", "Iron (mg)", "Calcium (mg)",
         "Total sugars (g)", "Saturated fat (g)", "Sodium (mg)")

# Ingredient words -> one dataset entry, chosen by hand. A second entry is the cooked or canned form.
OLIVE = "Oil, olive, salad or cooking"
OIL = "Oil, soybean, salad or cooking"
FOODS: dict[str, tuple[str, str | None]] = {}


def _add(names: str, raw: str, cooked: str | None = None) -> None:
    for name in names.split("|"):
        FOODS[name] = (raw, cooked)


_add("onion|red onion|white onion|yellow onion|brown onion", "Onions, raw")
_add("shallot", "Shallots, raw")
_add("spring onion|green onion|scallion", "Onions, spring or scallions (includes tops and bulb), raw")
_add("garlic|garlic clove", "Garlic, raw")
_add("ginger|ginger root", "Ginger root, raw")
_add("tomato", "Tomatoes, red, ripe, raw, year round average")
_add("tomato paste", "Tomato products, canned, paste, without salt added (Includes foods for USDA's Food Distribution Program)")
_add("carrot", "Carrots, raw")
_add("potato", "Potatoes, flesh and skin, raw")
_add("sweet potato", "Sweet potato, raw, unprepared (Includes foods for USDA's Food Distribution Program)")
_add("green bell pepper|bell pepper|capsicum|green capsicum|green pepper", "Peppers, sweet, green, raw")
_add("red bell pepper|red pepper", "Peppers, sweet, red, raw")
_add("cucumber", "Cucumber, with peel, raw")
_add("mushroom", "Mushrooms, white, raw")
_add("zucchini|courgette", "Squash, summer, zucchini, includes skin, raw")
_add("eggplant|aubergine|brinjal", "Eggplant, raw")
_add("spinach", "Spinach, raw")
_add("broccoli|broccoli floret", "Broccoli, raw")
_add("cauliflower|cauliflower floret", "Cauliflower, raw")
_add("cabbage", "Cabbage, raw")
_add("celery|celery stalk|celery rib", "Celery, raw")
_add("leek", "Leeks, (bulb and lower leaf-portion), raw")
_add("green bean|french bean", "Beans, snap, green, raw")
_add("pea|green pea", "Peas, green, raw")
_add("corn|sweet corn|sweetcorn", "Corn, sweet, yellow, raw")
_add("pumpkin", "Pumpkin, raw")
_add("parsnip", "Parsnips, raw")
_add("apple", "Apples, raw, with skin (Includes foods for USDA's Food Distribution Program)")
_add("lettuce|romaine lettuce", "Lettuce, cos or romaine, raw")
_add("lemon juice|juice lemon", "Lemon juice, raw")
_add("lime juice|juice lime", "Lime juice, raw")
_add("olive oil|extra virgin olive oil", OLIVE)
_add("oil|vegetable oil|cooking oil|neutral oil", OIL)
_add("sunflower oil", "Oil, sunflower, linoleic, (approx. 65%)")
_add("sesame oil", "Oil, sesame, salad or cooking")
_add("coconut oil", "Oil, coconut")
_add("butter|unsalted butter", "Butter, without salt")
_add("ghee|clarified butter", "Butter oil, anhydrous")
_add("milk|whole milk", "Milk, whole, 3.25% milkfat, with added vitamin D")
_add("soy milk|soymilk", "Soymilk, original and vanilla, unfortified")
_add("coconut milk", "Nuts, coconut milk, canned (liquid expressed from grated meat and water)")
_add("yogurt|yoghurt|plain yogurt|curd", "Yogurt, plain, whole milk")
_add("cream|heavy cream|fresh cream|whipping cream", "Cream, fluid, heavy whipping")
_add("sour cream", "Cream, sour, cultured")
_add("cheddar cheese|cheddar", "Cheese, cheddar")
_add("parmesan cheese|parmesan", "Cheese, parmesan, grated")
_add("feta cheese|feta", "Cheese, feta")
_add("mozzarella|mozzarella cheese", "Cheese, mozzarella, whole milk")
_add("tofu|firm tofu", "Tofu, raw, firm, prepared with calcium sulfate")
_add("rice|white rice|long grain rice|basmati rice", "Rice, white, long-grain, regular, raw, enriched",
     "Rice, white, long-grain, regular, enriched, cooked")
_add("brown rice", "Rice, brown, long-grain, raw (Includes foods for USDA's Food Distribution Program)", "Rice, brown, long-grain, cooked (Includes foods for USDA's Food Distribution Program)")
_add("lentil|brown lentil|green lentil", "Lentils, raw", "Lentils, mature seeds, cooked, boiled, without salt")
_add("red lentil|split red lentil|masoor dal", "Lentils, pink or red, raw")
_add("chickpea|chick pea|garbanzo bean|garbanzo", "Chickpeas (garbanzo beans, bengal gram), mature seeds, raw",
     "Chickpeas (garbanzo beans, bengal gram), mature seeds, cooked, boiled, without salt")
_add("kidney bean|red kidney bean|rajma", "Beans, kidney, all types, mature seeds, raw",
     "Beans, kidney, all types, mature seeds, cooked, boiled, without salt")
_add("black bean", "Beans, black, mature seeds, raw", "Beans, black, mature seeds, cooked, boiled, without salt")
_add("urad dal|urad", "Mungo beans, mature seeds, raw")
_add("mung bean|moong dal", "Mung beans, mature seeds, raw")
_add("chickpea flour|gram flour|besan", "Chickpea flour (besan)")
_add("flour|all purpose flour|plain flour", "Wheat flour, white, all-purpose, enriched, unbleached")
_add("whole wheat flour|atta", "Wheat flour, whole-grain (Includes foods for USDA's Food Distribution Program)")
_add("oat|rolled oat|oat flake", "Cereals, oats, regular and quick, not fortified, dry")
_add("split pea", "Peas, green, split, mature seeds, raw", "Peas, split, mature seeds, cooked, boiled, without salt")
_add("quinoa", "Quinoa, uncooked", "Quinoa, cooked")
_add("pasta|spaghetti|macaroni", "Pasta, dry, enriched", "Pasta, cooked, enriched, without added salt")
_add("peanut", "Peanuts, all types, raw")
_add("walnut", "Nuts, walnuts, english")
_add("almond", "Nuts, almonds")
_add("cashew|cashew nut", "Nuts, cashew nuts, dry roasted, without salt added")

_add("mustard oil", "Oil, mustard")
_add("corn oil", "Oil, corn, industrial and retail, all purpose salad or cooking")
_add("canola oil|rapeseed oil", "Oil, canola")
_add("vegetable broth|vegetable stock", "Soup, vegetable broth, ready to serve")
_add("soy sauce", "Soy sauce made from soy and wheat (shoyu)")
_add("pine nut", "Nuts, pine nuts, dried")
_add("raisin", "Raisins, dark, seedless (Includes foods for USDA's Food Distribution Program)")
_add("banana", "Bananas, raw")
_add("tahini", "Seeds, sesame butter, tahini, type of kernels unspecified")
_add("bulgur|bulghur|bulgur wheat", "Bulgur, dry", "Bulgur, cooked")
_add("cream cheese", "Cheese, cream")
_add("buttermilk", "Milk, buttermilk, fluid, cultured, lowfat")
_add("toor dal|toor dhal|pigeon pea", "Pigeon peas (red gram), mature seeds, raw")
_add("black eyed pea|cowpea", "Cowpeas, common (blackeyes, crowder, southern), mature seeds, raw")
_add("white bean|cannellini bean|navy bean", "Beans, white, mature seeds, raw", "Beans, white, mature seeds, cooked, boiled, without salt")
_add("moong dhal", "Mung beans, mature seeds, raw")
_add("puréed tomato|pureed tomato", "Tomato products, canned, puree, without salt added")
_add("full fat yogurt|full fat yoghurt", "Yogurt, plain, whole milk")
_add("tomato puree|tomato purée", "Tomato products, canned, puree, without salt added")
_add("diced tomato|crushed tomato|stewed tomato|plum tomato", "Tomatoes, red, ripe, canned, packed in tomato juice")
_add("white cabbage", "Cabbage, raw")
_add("sweet pea", "Peas, green, raw")
_add("baking potato|average tomato|average size onion", "Potatoes, flesh and skin, raw")
FOODS["average tomato"] = FOODS["tomato"]
FOODS["average size onion"] = FOODS["onion"]

_add("sugar|white sugar|granulated sugar|white granulated sugar|granulated white sugar|granulated white sugar|caster sugar|superfine sugar", "Sugars, granulated")
_add("brown sugar|light brown sugar|dark brown sugar", "Sugars, brown")
_add("powdered sugar|icing sugar|confectioners sugar|confectioner sugar", "Sugars, powdered")
_add("honey", "Honey")
_add("maple syrup", "Syrups, maple")
_add("cornstarch|corn starch", "Cornstarch")
_add("rice flour", "Rice flour, white, unenriched")
_add("cocoa powder|unsweetened cocoa powder|cocoa", "Cocoa, dry powder, unsweetened")
_add("peanut butter", "Peanut butter, smooth style, without salt")
_add("sweetened condensed milk|condensed milk", "Milk, canned, condensed, sweetened")
_add("evaporated milk", "Milk, canned, evaporated, with added vitamin D and without added vitamin A")
_add("all purpose flour|unbleached all purpose flour|white flour", "Wheat flour, white, all-purpose, enriched, unbleached")
_add("self raising flour|self rising flour", "Wheat flour, white, all-purpose, self-rising, enriched")
_add("semolina|semolina flour", "Semolina, enriched")
_add("cornmeal", "Cornmeal, whole-grain, yellow")
_add("sesame seed", "Seeds, sesame seeds, whole, dried")
_add("orange", "Oranges, raw, all commercial varieties")
_add("strawberry", "Strawberries, raw")
_add("mango|ripe mango", "Mangos, raw")
_add("pineapple", "Pineapple, raw, all varieties")
# Names used by the public-domain MedlinePlus recipes; each is the same food as a hand-checked record, not a guess at a different one.
_add("watermelon|cubed watermelon", "Watermelon, raw")
_add("pineapple juice", "Pineapple juice, canned or bottled, unsweetened, without added ascorbic acid")
_add("nonfat milk powder|nonfat dry milk", "Milk, dry, nonfat, regular, with added vitamin A and vitamin D")
_add("extra firm tofu", "Tofu, raw, firm, prepared with calcium sulfate")
_add("orzo|tiny pasta", "Pasta, dry, enriched", "Pasta, cooked, enriched, without added salt")
_add("peach|peache", "Peaches, yellow, raw")
_add("avocado", "Avocados, raw, all commercial varieties")
_add("date", "Dates, medjool")
_add("plantain|ripe plantain", "Plantains, yellow, raw")
_add("okra", "Okra, raw")
_add("yam", "Yam, raw")
_add("orange juice", "Orange juice, raw (Includes foods for USDA's Food Distribution Program)")
_add("apple juice", "Apple juice, canned or bottled, unsweetened, without added ascorbic acid")
_add("pistachio", "Nuts, pistachio nuts, raw")
FOODS["clove garlic"] = FOODS["garlic"]
FOODS["stick butter"] = FOODS["butter"]
FOODS["squeezed lemon juice"] = FOODS["lemon juice"]
FOODS["squeezed lime juice"] = FOODS["lime juice"]

# Indian names, each only where the food table has the same thing. Jaggery has no record and stays unmatched.
_add("maida|maida mavu", "Wheat flour, white, all-purpose, enriched, unbleached")
_add("dahi|full fat plain yoghurt|natural yoghurt", "Yogurt, plain, whole milk")
_add("full fat milk|warm milk|chilled milk", "Milk, whole, 3.25% milkfat, with added vitamin D")
_add("groundnut", "Peanuts, all types, raw")
_add("coconut|coconut flesh|ground coconut|grated coconut", "Nuts, coconut meat, raw")
# chana dal is split desi Bengal gram and has no exact USDA/CoFID record (whole/Kabuli chickpea is a proxy).
_add("green gram", "Mung beans, mature seeds, raw")
_add("black gram", "Mungo beans, mature seeds, raw")
_add("pistachio nut", "Nuts, pistachio nuts, raw")
_add("white raisin|golden raisin", "Raisins, golden, seedless")
_add("poppy seed", "Spices, poppy seed")
_add("paneer", "Cheese, Paneer")
_add("butter|unsalted butter|cold butter|salted butter|stick unsalted butter", "Butter, without salt")
_add("hard egg|hard boiled egg", "Egg, whole, cooked, hard-boiled")
_add("cultured buttermilk", "Milk, buttermilk, fluid, cultured, lowfat")
_add("low sodium chicken broth|reduced sodium chicken broth", "Soup, chicken broth, ready-to-serve")
_add("yellow split pea", "Peas, split, mature seeds, raw", "Peas, split, mature seeds, cooked, boiled, without salt")
_add("corn meal", "Cornmeal, whole-grain, yellow")
_add("all purpose bleached flour|bleached all purpose flour", "Wheat flour, white, all-purpose, enriched, unbleached")
_add("whipped cream|light whipping cream", "Cream, fluid, light whipping")
_add("swiss cheese", "Cheese, swiss")
_add("goat cheese", "Cheese, goat, soft type")
_add("cottage cheese", "Cheese, cottage, creamed, large or small curd")
_add("cod|cod fillet", "Fish, cod, Atlantic, raw")
_add("tuna|canned tuna", "Fish, tuna, light, canned in water, without salt, drained solids")
_add("ground lamb|lamb mince|minced lamb", "Lamb, ground, raw")
_add("lean beef|lean ground beef", "Beef, ground, 90% lean meat / 10% fat, raw")
_add("pork tenderloin", "Pork, fresh, loin, tenderloin, separable lean only, raw")
_add("flaxseed|flax seed|ground flaxseed", "Seeds, flaxseed")
_add("chia|chia seed", "Seeds, chia seeds, dried")
_add("pumpkin seed|pumpkin seed kernel|pepita", "Seeds, pumpkin and squash seed kernels, dried")
_add("sunflower seed", "Seeds, sunflower seed kernels, dried")
_add("unsweetened desiccated coconut|desiccated coconut|dry coconut", "Nuts, coconut meat, dried (desiccated), not sweetened")
_add("dutch aubergine", "Eggplant, raw")
_add("spanish onion", "Onions, raw")
_add("button mushroom", "Mushrooms, white, raw")
_add("asparagu", "Asparagus, raw")
_add("center cut salmon fillet|salmon steak", "Fish, salmon, Atlantic, farmed, raw")
_add("american cheese", "Cheese, pasteurized process, American, fortified with vitamin D")
_add("russet potato", "Potatoes, flesh and skin, raw")
_add("risotto rice", "Rice, white, long-grain, regular, raw, enriched")
_add("golden delicious apple", "Apples, raw, with skin (Includes foods for USDA's Food Distribution Program)")
# South Indian names. Ragi has a record only as "millet", a different grain, so it stays unmatched.
_add("urad dhal|urad bean|white urad dal|white urad dhal|skinless white urad dal", "Mungo beans, mature seeds, raw")
_add("toor dal|toor dhal|toovar dhal|toovar dal|tur dal", "Pigeon peas (red gram), mature seeds, raw")
_add("yellow moong dal|split yellow moong dal|yellow moong dhal|moong dal|moong dhal", "Mung beans, mature seeds, raw")
_add("semolina|white semolina|rava|upma rava|sooji|suji", "Semolina, enriched")
_add("parboiled rice|parboiled short grain rice|parboiled long grain rice", "Rice, white, long-grain, parboiled, enriched, dry")
_add("gingely oil|til oil", "Oil, sesame, salad or cooking")
_add("broken cashew|cashew half|cashew halve|broken cashew nut", "Nuts, cashew nuts, raw")
for _leaf in ("chopped coriander leaf", "coriander leaf"):
    FOODS.pop(_leaf, None)

_add("basmati", "Rice, white, long-grain, regular, raw, enriched", "Rice, white, long-grain, regular, enriched, cooked")
# Egg, chicken and seafood, only where the line leaves no doubt about bone, shell or whether it is already cooked.
_add("egg|standard egg|chicken egg|beaten egg", "Egg, whole, raw, fresh")
_add("egg yolk", "Egg, yolk, raw, fresh")
_add("egg white", "Egg, white, raw, fresh")
_add("boneless chicken breast|boneless chicken breast halve|chicken breast|chicken breast fillet",
     "Chicken, broiler or fryers, breast, skinless, boneless, meat only, raw")
_add("boneless chicken thigh", "Chicken, broilers or fryers, dark meat, thigh, meat only, raw")
_add("salmon fillet", "Fish, salmon, Atlantic, farmed, raw")
_add("shrimp|prawn", "Crustaceans, shrimp, raw")
# What a line must also say before the mapping above can be used.
NEEDS = [(re.compile(r"^chicken breast"), re.compile(r"boneless|skinless|fillet", re.I)),
         (re.compile(r"^(?:shrimp|prawn)$"), re.compile(r"peeled|shelled", re.I))]
RAW_ONLY = re.compile(r"chicken|salmon|shrimp|prawn")

# Further names that mean one thing only.
_add("ground beef|minced beef|beef mince", "Beef, ground, 80% lean meat / 20% fat, raw")
_add("bacon|slice bacon|strip bacon", "Pork, cured, bacon, unprepared")
_add("ground pork|pork mince", "Pork, fresh, ground, raw")
_add("chicken broth|chicken stock", "Soup, chicken broth, ready-to-serve")
_add("beef broth|beef stock", "Soup, beef broth or bouillon canned, ready-to-serve")
_add("worcestershire sauce", "Sauce, worcestershire")
_add("fish sauce", "Sauce, fish, ready-to-serve")
_add("oyster sauce", "Sauce, oyster, ready-to-serve")
_add("light soy sauce|dark soy sauce", "Soy sauce made from soy and wheat (shoyu)")
_add("tomato sauce", "Tomato products, canned, sauce")
_add("ketchup|tomato ketchup", "Catsup")
_add("mayonnaise", "Salad dressing, mayonnaise, regular")
_add("palm oil", "Oil, palm")
_add("peanut oil|groundnut oil", "Oil, peanut, salad or cooking")
_add("lard", "Lard")
_add("margarine", "Margarine, regular, 80% fat, composite, stick, with salt")
_add("shortening|vegetable shortening", "Shortening, vegetable, household, composite")
_add("bread flour", "Wheat flour, white, bread, enriched")
_add("cake flour|cake and pastry flour", "Wheat flour, white, cake, enriched")
_add("bread crumb|breadcrumb|dry bread crumb", "Bread, crumbs, dry, grated, plain")
_add("pecan", "Nuts, pecans")
_add("ground almond|almond meal", "Nuts, almonds")
_add("ricotta cheese|ricotta", "Cheese, ricotta, whole milk")
_add("mascarpone cheese|mascarpone", "Cheese, Mascarpone")
_add("monterey jack cheese", "Cheese, monterey")
_add("heavy whipping cream", "Cream, fluid, heavy whipping")
_add("black olive", "Olives, ripe, canned (small-extra large)")
_add("white wine|dry white wine", "Alcoholic beverage, wine, table, white")
_add("red wine|dry red wine", "Alcoholic beverage, wine, table, red")
_add("molasse|molasses", "Molasses")
_add("corn syrup|light corn syrup", "Syrups, corn, light")
_add("turnip", "Turnips, raw")
_add("bean sprout", "Mung beans, mature seeds, sprouted, raw")
# Salt is weighed when the line gives an amount; otherwise the estimate says the salt is not known.
SALT = ("salt", "table salt", "sea salt", "kosher salt", "coarse salt", "non iodised salt")

# Leaves, saffron and ice add next to nothing even by the cup.
NEGLIGIBLE = re.compile(r"\b(?:cilantro|coriander lea(?:f|ves)|mint|saffron|curcuma|crushed ice|ice cubes?|juice of [½¼\d] (?:lemon|lime))\b")

# Spice-like items by any spelling ("2 cm piece ginger", "green cardamom pods").
SPICE = re.compile(r"\b(?:cardamom|chill?ie?s?|chile|chilli|masala|cinnamon|star anise|jeera|rai|amchur|ginger|tamarind|mustard seed|"
                   r"rock salt|ginger garlic paste|garlic paste|curry lea(?:f|ves?)|coriander lea(?:f|ves?)|asafoetida|nutmeg|tea lea(?:f|ves?))\b")

# Too small or nutrition-free to change a serving estimate; they are listed to the reader as not counted.
SMALL = set((
    "salt|water|pepper|black pepper|white pepper|ground black pepper|ground pepper|cayenne|cayenne pepper|ground cayenne pepper|"
    "paprika|ground paprika|turmeric|ground turmeric|turmeric powder|cumin|ground cumin|cumin seed|cumin powder|coriander|"
    "ground coriander|coriander seed|coriander powder|mustard seed|fenugreek seed|curry leaf|curry leave|bay leaf|bay leave|bay|"
    "haldi|zheera|cinnamon|cinnamon stick|ground cinnamon|nutmeg|ground nutmeg|clove|cardamom|asafoetida|hing|garam masala|chile powder|"
    "chili powder|chilli powder|red chile powder|red chili powder|red chilli powder|curry powder|oregano|dried oregano|basil|"
    "thyme|rosemary|sage|savory|dill|mint|parsley|cilantro|coriander leaf|coriander leave|italian seasoning|red pepper flake|"
    "vanilla|vanilla extract|pure vanilla extract|vanilla essence|yeast|active yeast|active dry yeast|instant yeast|dry yeast|"
    "boiling water|hot water|lukewarm water|carbonated water|ice|ice cube|table salt|kosher salt|dash salt|non iodised salt|"
    "allspice|ground allspice|cinnamon powder|powdered cinnamon|cardamom powder|cardamom pod|ground cardamom|ground ginger|"
    "ground white pepper|citric acid|cream of tartar|cream tartar|rosemary|marjoram|chive|mint leave|mint leaf|dill weed|"
    "onion powder|granulated garlic|chipotle powder|asafoetida powder|berbere spice blend|stick cinnamon|apple cider vinegar|"
    "cider vinegar|mustard|dijon mustard|orange blossom water|rose water|"
    "sea salt|coarse salt|some salt|warm water|cold water|potable water|white wine vinegar|red wine vinegar|balsamic vinegar|"
    "white vinegar|wine vinegar|black peppercorn|peppercorn|tarragon|cilantro leaf|cilantro leave|basil leaf|basil leave|kadi patta|"
    "panch puran|hing powder|pinch hing powder|cooking spray|green chillie|red chillie|chillie|red chile|serrano|serrano pepper|"
    "jalapeño|chipotle chile|ancho chile|thai green chile|garlic powder|black mustard seed|ground cumin seed|paprika powder|"
    "chile pepper powder|sage|lemon|lime|juice 1 lemon|juice 1 lime|lemon zest|lime zest|"
    "chile|chilli|chili|green chile|green chili|green chilli|green chilly|chile pepper|jalapeno|vinegar|baking soda|baking powder|"
    "soda bicarbonate|bicarbonate soda|garlic salt|lemon pepper|hot paprika|sweet paprika|coriander stem|seasoned salt|black pepper corn|lemongrass"
).split("|"))

VAGUE_OK = re.compile(r"to taste|for garnish|to garnish|as garnish|\boptional\b|for serving|to serve", re.I)
FRACTION = {"½": .5, "¼": .25, "¾": .75, "⅓": 1 / 3, "⅔": 2 / 3, "⅛": .125}
NUMBER = r"(?:\d+\s+\d/\d|\d+/\d+|\d+(?:\.\d+)?\s*[½¼¾⅓⅔⅛]?|[½¼¾⅓⅔⅛])"
QUANTITY = re.compile(rf"^\s*(?:about |approximately |approx\.? )?({NUMBER}|(?:one|two|three|four|half|a)\b)(?:\s*(?:-|–|to)\s*({NUMBER}))?\s*", re.I)
UNIT = re.compile(r"^(cups?|tablespoons?|tbsps?|tbs|teaspoons?|tsps?|grams?|gm|g|kilograms?|kg|millilit(?:er|re)s?|ml|"
                  r"lit(?:er|re)s?|l|ounces?|oz|pounds?|lbs?|cloves?(?= (?:of )?garlic)|inch(?:es)?|pinch(?:es)?|cans?|bunch(?:es)?|"
                  r"pints?|sticks?(?= (?:of )?butter)|packets?|slices?|spears?|handfuls?|sprigs?|stalks?|ribs?|heads?|pieces?)\b\.?\s*(?:of\s+)?", re.I)
DROP = re.compile(
    r"\b(?:large|medium|small|sized|big|whole|fresh|freshly|finely|coarsely|roughly|thinly|chopped|sliced|diced|minced|grated|"
    r"crushed|peeled|cubed|shredded|halved|quartered|rinsed|washed|drained|cooked|boiled|canned|tinned|dried|dry|raw|ripe|"
    r"mashed|crumbly|crumbled|fragrant|trimmed|thick|thin|"
    r"unsalted(?= chickpea)|organic|leftover|uncooked|split(?= green)|baking(?= potato)|firmly|packed|heaped|level|softened|melted|skinless|husked|of)\b", re.I)


def number(text: str) -> float:
    text = text.strip().lower()
    if text in ("one", "a"):
        return 1
    if text in ("two", "three", "four", "half"):
        return {"two": 2, "three": 3, "four": 4, "half": .5}[text]
    total = 0.0
    for symbol, value in FRACTION.items():
        if symbol in text:
            total, text = total + value, text.replace(symbol, " ")
    for part in text.split():
        top, _, bottom = part.partition("/")
        total += float(top) / float(bottom) if bottom else float(top)
    return total


def singular(word: str) -> str:
    if word == "chilies":
        return "chilli"
    if word.endswith("oes"):
        return word[:-2]
    if word in ("chickpeas", "peas"):
        return word[:-1]
    if word.endswith("ies") and len(word) > 4:
        return word[:-3] + ("ie" if word in ("chillies",) else "y")
    if word.endswith("s") and not word.endswith("ss") and len(word) > 2:
        return word[:-1]
    return word


def parse(line: str) -> dict:
    """{amount, unit, name, cooked} for one ingredient line. `amount` is None when the line gives none."""
    cooked = bool(re.search(r"\bcooked\b|\bboiled\b|\bcanned\b|\btinned\b|\bcans?\b", line, re.I)) \
        or bool(re.search(r"\bdrained\b", line, re.I) and not re.search(r"\brins", line, re.I))  # drained, not just washed
    text = re.sub(r"\([^)]*\)", " ", line.lower()).replace("⁄", "/").replace(" ea. ", " ")
    amount = unit = None
    match = QUANTITY.match(text)
    if match:
        amount = number(match.group(1))
        if match.group(2):
            amount = (amount + number(match.group(2))) / 2
        text = text[match.end():]
        found = UNIT.match(text)
        if found:
            unit, text = found.group(1), text[found.end():]
    size = next((s for s in ("large", "small", "medium") if re.search(rf"\b{s}\b", text)), None)
    text = re.sub(r"^(?:large|medium|small)\s+", "", text.strip())
    text = re.split(r" cut into |[,;:]| or | preferably | for | to taste| as | - | – | such | plus ", text)[0]
    name = " ".join(singular(w) for w in DROP.sub(" ", text).replace("-", " ").split()).strip(" .")
    name = re.sub(r"^and\s+", "", name)
    name = re.sub(r"\s+(?:clove|floret)$", "", name) if name not in FOODS and name not in SMALL else name
    return {"amount": amount, "unit": unit, "name": name, "cooked": cooked, "size": size, "line": line.lower()}


def portion(food: dict, wanted: str, line: str) -> float | None:
    """Grams of one `wanted` (cup, tbsp, tsp, clove, large, medium, small) from the dataset's portion list."""
    words = {"cup": r"\bcup\b", "tbsp": r"\b(?:tbsp|tablespoon)\b", "tsp": r"\b(?:tsp|teaspoon)\b", "clove": r"^1 clove\b|^clove\b",
             "slice": r"\bslice\b", "spear": r"\bspear\b",
             "large": r"\blarge\b", "medium": r"\bmedium\b", "small": r"\bsmall\b"}
    options = [(p["description"].lower(), p["grams"]) for p in food.get("portions", [])
               if re.search(words[wanted], p["description"].lower()) and p["grams"]]
    if wanted in ("large", "medium", "small"):
        options = [(d, g) for d, g in options if not re.search(r"\b(?:cup|slice|leaf|ring|strip|wedge)\b", d)]
    if not options:
        return None
    described = [g for d, g in options
                 if any(w in d and w in line for w in ("chopped", "sliced", "diced", "shredded", "minced", "grated", "whole"))]
    grams = described[0] if described else options[0][1]
    count = re.match(r"^\s*(\d+(?:\.\d+)?)\s", options[0][0])
    return grams / float(count.group(1)) if count and float(count.group(1)) else grams


def grams_for(item: dict, food: dict) -> float | None:
    amount, unit = item["amount"], (item["unit"] or "")
    if amount is None:
        return None
    mass = {"g": 1, "gm": 1, "gram": 1, "grams": 1, "kg": 1000, "kilogram": 1000, "kilograms": 1000, "oz": 28.35, "ounce": 28.35,
            "ounces": 28.35, "lb": 453.6, "lbs": 453.6, "pound": 453.6, "pounds": 453.6}
    if unit in mass:
        return amount * mass[unit]
    line = item["line"]
    # A weight printed by the recipe itself, "(45 g)", beats a dataset cup weight.
    printed_g = re.search(r"\(\s*(?:about |~)?(\d+(?:\.\d+)?)\s*(kg|g(?:rams?)?)\b([^)]*)\)", line)
    if printed_g and not unit.startswith("can"):
        if "twice" in line:
            return None
        return float(printed_g.group(1)) * (1000 if printed_g.group(2) == "kg" else 1) * (amount if "each" in printed_g.group(3) else 1)
    if unit.startswith("can") and re.search(r"tomato|coconut milk", item["name"]):
        printed = re.search(r"(\d+(?:\.\d+)?)\s*(g|oz|ounces?)\b", line)
        if printed:
            return amount * float(printed.group(1)) * (1 if printed.group(2) == "g" else 28.35)
    if unit.startswith("stick") and item["name"].endswith("butter"):
        return amount * 113.0
    if unit.startswith("pint"):
        cup = portion(food, "cup", line)
        return amount * 2 * cup if cup else None
    if re.match(r"(?:cup|can)", unit):
        # A can is counted only when the line says how many cups it holds.
        if unit.startswith("can"):
            cups = re.search(rf"({NUMBER})\s*cups?", line)
            if not cups:
                return None
            amount *= number(cups.group(1))
        each = portion(food, "cup", line)
    elif re.match(r"(?:tablespoon|tbsp|tbs)", unit):
        each = portion(food, "tbsp", line) or (portion(food, "tsp", line) or 0) * 3 or (portion(food, "cup", line) or 0) / 16
    elif re.match(r"(?:teaspoon|tsp)", unit):
        each = portion(food, "tsp", line) or (portion(food, "tbsp", line) or 0) / 3 or (portion(food, "cup", line) or 0) / 48
    elif unit.startswith(("ml", "millilit", "lit")) or unit == "l":
        cup = portion(food, "cup", line)
        each = cup / 236.6 * (1000 if unit == "l" or unit.startswith("lit") else 1) if cup else None
    elif unit.startswith("clove"):
        each = portion(food, "clove", line)
    elif unit.startswith("slice"):
        each = portion(food, "slice", line)
    elif unit.startswith("spear"):
        each = portion(food, "spear", line)
    elif unit.startswith(("stalk", "rib")) and item["name"] == "celery":
        each = next((p["grams"] for p in food.get("portions", []) if re.search(r"\bstalk, medium\b", p["description"].lower())), None)
    elif not unit:
        if item["name"] in ("egg yolk", "egg white"):
            each = portion(food, item["size"] or "large", line)
        elif item["name"] == "stick butter":
            each = 113.0
        elif item["name"] in ("garlic", "garlic clove", "clove garlic"):  # "2 garlic cloves" / "3 garlic"
            each = portion(food, "clove", line) if "clove" in line else None
        else:
            each = portion(food, item["size"] or "medium", line) or (_single(food) if item["size"] in (None, "medium") else None)
    else:
        return None
    return amount * each if each else None


def _single(food: dict) -> float | None:
    """A portion described as one of the thing itself ("1 eggplant, unpeeled", "1 fruit"), when no size is listed."""
    head = food["name"].split(",")[0].lower().rstrip("s")
    names = {head, head.replace(" ", ""), "fruit"}
    options = [(p["description"].lower(), p["grams"]) for p in food.get("portions", [])]
    for description, grams in sorted(options, key=lambda o: "peeled," in o[0]):  # whole before peeled
        found = re.match(r"1 ([a-z]+(?: [a-z]+)?)", description)
        if found and any(found.group(1).startswith(n) for n in names) and "yields" not in description:
            return grams
    return None


def servings_count(text: str | None) -> float | None:
    """A number of servings only when the page states a plain number or range of servings or people."""
    match = re.fullmatch(rf"\s*(?:serves\s+|about\s+|makes\s+)?(\d{{1,2}})(?:\s*(?:-|–|to)\s*(\d{{1,2}}))?\s*(?:servings?|people|persons?|portions)?\s*",
                         (text or "").lower())
    if not match:
        return None
    low, high = int(match.group(1)), int(match.group(2) or match.group(1))
    return (low + high) / 2 if low else None


NET_METHOD = ("Net carbohydrate = total carbohydrate minus dietary fibre, using food records whose carbohydrate figure "
              "includes fibre (USDA 'by difference').")


def carbohydrate(totals: list, rows: list[dict], by_name: dict, comp: Composition) -> dict:
    """Total carbohydrate, fibre, net carbohydrate and the share of energy. Anything that cannot be worked out is None."""
    energy, total, fibre = totals[0], totals[2], totals[4]
    # UK records report available carbohydrate, without fibre. Subtracting fibre again would be wrong, so net
    # carbohydrate is left out unless every such record has no fibre to subtract.
    compatible = all(by_name[r["food"]]["source"] != "cofid" or comp.value(by_name[r["food"]], "fibre") == 0 for r in rows)
    net = round(max(total - fibre, 0), 1) if compatible and total is not None and fibre is not None else None
    share = round(total * 4 / energy, 3) if energy and total is not None else None
    return {"total": total, "fibre": fibre, "net": net, "energy_share": share, "net_method": NET_METHOD if net is not None else None}


def nutrient_values(comp: Composition, food: dict) -> list:
    out = [comp.value(food, n) for n in NUTRIENTS]
    # Sugars are part of carbohydrate, so a food with none of the second has none of the first.
    if out[7] is None and out[2] == 0:
        out[7] = 0.0
    return out


_MASS_UNIT = {"g", "gm", "gram", "grams", "kg", "kilogram", "kilograms", "oz", "ounce", "ounces", "lb", "lbs", "pound", "pounds"}


def _is_weighed_line(line: str) -> bool:
    item = parse(line)
    if (item["unit"] or "").lower() in _MASS_UNIT:
        return True
    return bool(re.search(r"\(\s*(?:about |~)?\d+(?:\.\d+)?\s*(?:kg|g(?:rams?)?)\b", line, re.I))


# Lines with no stated amount for these may be left uncounted in a lower-bound estimate (the figure then understates).
UNSTATED_OK = re.compile(r"\b(?:oil|ghee|butter|sugar|lemon juice|lime juice)\b", re.I)


def estimate(recipe: dict, comp: Composition, by_name: dict[str, dict], lower_bound: bool = False) -> dict:
    """{"available": True, per_serving, rows, ...} or {"available": False, "reasons": [...]}."""
    servings = servings_count(recipe["servings"])
    rows, not_counted, problems, uncounted_food, left_out = [], [], [], [], []
    salt_unknown = False
    # A recipe that states the weight of every ingredient needs no reading of its lines.
    weighed = recipe.get("weighed") or []
    for row in weighed:
        food = by_name.get(row["food"])
        if food is None:
            problems.append(f"No checked food record for: {row['ingredient']}")
            continue
        rows.append({"ingredient": row["ingredient"], "food": food["name"], "grams": row["grams"], "id": food["food_id"],
                     "values": nutrient_values(comp, food)})
    basis = "serving" if servings else "recipe"
    # A sum of ingredients is wrong when part of them is thrown away.
    if re.search(r"\bwhey\b|cheese ?cloth|muslin|discard (?:most of )?the (?:water|liquid|milk)", " ".join(recipe.get("steps", [])), re.I):
        problems.append("Whey is drained off, so adding up the ingredients would overstate it.")
    if any(re.search(r"\bcups?\b|\d\s*(?:ml|litres?|liters?)\b", line, re.I) and re.search(r"\boil\b|\bghee\b", line, re.I)
           and re.search(r"\bfry|\bfrying", line, re.I) for line in recipe["_lines"]):
        problems.append("Most of the frying oil stays in the pan, and how much is eaten is not known.")
    for line in [] if weighed else recipe["_lines"]:
        item = parse(line)
        if item["name"] in SALT:
            food = by_name.get("Salt, table")
            grams = grams_for(item, food) if food else None
            if grams is None:
                salt_unknown = True
                not_counted.append(line)
            else:
                rows.append({"ingredient": line, "food": food["name"], "grams": round(grams, 1), "id": food["food_id"],
                             "values": nutrient_values(comp, food)})
            continue
        small = item["name"] in SMALL or all(part.strip() in SMALL for part in re.split(r"\band\b|&", item["name"]) if part.strip())
        optional = bool(re.search(r"\boptional\b", line, re.I))
        chosen = FOODS.get(item["name"])
        if item["name"] == "wheat flour" and re.search(r"\bwhole[- ]?wheat\b", line, re.I):  # "whole" is otherwise dropped
            chosen = FOODS["whole wheat flour"]
        if re.search(r"desiccated|dried coconut|dry coconut|coconut (?:powder|water)", line, re.I):
            chosen = None
        if chosen and (any(name.search(item["name"]) and not needed.search(line) for name, needed in NEEDS)
                       or (RAW_ONLY.search(item["name"]) and item["cooked"])
                       or (item["name"].endswith("breast") and re.search(r"bone[- ]in|with (?:the )?bone|skin[- ]on", line, re.I))):
            chosen = None
        if NEGLIGIBLE.search(line.lower()) and not re.search(r"chutney|paste|sauce", item["name"]):
            not_counted.append(line)
            continue
        water = item["name"].endswith("water") and "coconut" not in item["name"]
        small = small or water or bool(not chosen and SPICE.search(item["name"]))
        if optional or (small and (item["unit"] not in ("cup", "cups") or water)):
            not_counted.append(line)
            continue
        if not chosen:
            if item["amount"] is None and VAGUE_OK.search(line):
                not_counted.append(line)
                uncounted_food.append(line)
            else:
                problems.append(f"No checked food record for: {line}")
            continue
        if chosen[1] and re.search(r",.*\b(?:cooked|boiled) and drained", line, re.I) and not re.search(r"\bcans?\b|canned", line, re.I):
            problems.append(f"Weight can't be worked out for: {line} (before or after cooking is not said)")
            continue
        food = by_name.get(chosen[1] if item["cooked"] and chosen[1] else chosen[0])
        grams = grams_for(item, food) if food else None
        if grams is None:
            if VAGUE_OK.search(line):
                not_counted.append(line)
                uncounted_food.append(line)
            elif lower_bound and item["amount"] is None and UNSTATED_OK.search(item["name"]):
                not_counted.append(line)
                uncounted_food.append(line)
                left_out.append(line)
            else:
                problems.append(f"Weight can't be worked out for: {line}")
            continue
        rows.append({"ingredient": line, "food": food["name"], "grams": round(grams, 1), "id": food["food_id"],
                     "values": nutrient_values(comp, food)})
    if lower_bound and (not servings or not left_out):
        problems.append("Not a lower-bound case.")
    if problems or not rows:
        return {"available": False, "reasons": problems or ["No ingredient could be counted."]}
    totals = []
    for i in range(len(NUTRIENTS)):
        values = [r["values"][i] for r in rows]
        totals.append(None if any(v is None for v in values) else
                      round(sum(v * r["grams"] / 100 for v, r in zip(values, rows)) / (servings or 1), 1))
    carbs = carbohydrate(totals, rows, by_name, comp)
    sources = {}
    for r in rows:
        food = by_name[r["food"]]
        sources[food["source"]] = comp.meta["sources"][food["source"]]["name"]
    is_weighed = bool(weighed) or (bool(rows) and all(_is_weighed_line(r["ingredient"]) for r in rows))
    return {"available": True, "basis": basis, "servings": servings, "columns": list(UNITS), "per_serving": totals,
            "carbs": carbs, "weighed": is_weighed, "salt_unknown": salt_unknown, "uncounted_food": uncounted_food, "left_out": left_out,
            "portion_grams": round(sum(r["grams"] for r in rows) / (servings or 1)),
            "rows": [{k: r[k] for k in ("ingredient", "food", "grams")} for r in rows], "not_counted": not_counted,
            "datasets": sorted(sources.values())}
