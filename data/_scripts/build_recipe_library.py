"""Builds the recipe library from the Wikibooks Cookbook (text CC BY-SA 4.0) and the photos its recipe pages use.

    python build_recipe_library.py fetch    # download page text through the MediaWiki API (cached)
    python build_recipe_library.py build    # parse, screen, write recipes.jsonl and report.json (no network)
    python build_recipe_library.py images   # licence check and download the page's own photo, then build again

Rules: nothing is invented; a value the page does not give stays null; a recipe is labelled vegetarian only if the
screen of its title, ingredient and method text finds no meat, fish or egg word, and anything else says what it found;
a photo is used only if the recipe's own page shows it and its licence is free.
To add a source of pages, add a category to ROOTS.
"""
from __future__ import annotations

import html
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "food" / "recipe_library"
RAW, IMAGES = ROOT / "raw", ROOT / "images"
API = "https://en.wikibooks.org/w/api.php"
AGENT = "NutriVantaDemo/1.0 (recipe library research)"
ROOTS = ["Category:Recipes", "Category:Vegetarian recipes", "Category:Vegan recipes", "Category:Indian recipes"]
TEXT_LICENCE = {"name": "CC BY-SA 4.0", "url": "https://creativecommons.org/licenses/by-sa/4.0/"}


def get(url: str) -> bytes:
    for attempt in range(6):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": AGENT}), timeout=60) as r:
                return r.read()
        except urllib.error.HTTPError as error:
            if error.code not in (429, 503):
                raise
            time.sleep(int(error.headers.get("Retry-After") or 0) or 10 * (attempt + 1))
        except (urllib.error.URLError, TimeoutError):
            time.sleep(5 * (attempt + 1))
    raise RuntimeError(f"gave up on {url}")


def api(**params):
    """Yields each result batch, following the API's continuation."""
    params = {"format": "json", "formatversion": "2", "maxlag": "5", **params}
    more = {}
    while True:
        data = json.loads(get(API + "?" + urllib.parse.urlencode({**params, **more})))
        if "error" in data:
            if data["error"].get("code") == "maxlag":
                time.sleep(8)
                continue
            raise RuntimeError(data["error"])
        yield data
        if "continue" not in data:
            return
        more = data["continue"]
        time.sleep(0.4)


def fetch() -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    pages: dict[str, dict] = {}
    for root in ROOTS:
        for data in api(action="query", generator="categorymembers", gcmtitle=root, gcmnamespace="102", gcmlimit="50",
                        prop="revisions|categories", rvprop="content|ids|timestamp", rvslots="main", cllimit="max"):
            for p in data.get("query", {}).get("pages", []):
                page = pages.setdefault(p["title"], {"title": p["title"], "categories": []})
                if "revisions" in p:
                    rev = p["revisions"][0]
                    page.update(revid=rev["revid"], timestamp=rev["timestamp"], text=rev["slots"]["main"]["content"])
                page["categories"] = sorted(set(page["categories"]) |
                                            {c["title"].removeprefix("Category:") for c in p.get("categories", [])})
            print(root, len(pages), flush=True)
    (RAW / "pages.json").write_text(json.dumps({"retrieved": date.today().isoformat(), "pages": pages},
                                               ensure_ascii=False), encoding="utf-8")


# ---- wikitext -----------------------------------------------------------------------------------------------

FRACTIONS = {"1/2": "½", "1/4": "¼", "3/4": "¾", "1/3": "⅓", "2/3": "⅔"}


def template(match: re.Match) -> str:
    parts = [p.strip() for p in match.group(1).split("|")]
    name, args = parts[0].lower(), [p for p in parts[1:] if "=" not in p]
    if name in ("frac", "fraction", "sfrac"):
        if len(args) == 3:
            return f"{args[0]} {args[1]}/{args[2]}"
        text = "/".join(args) if len(args) == 2 else f"1/{args[0]}" if args else ""
        return FRACTIONS.get(text, text)
    if name in ("convert", "cvt") and len(args) >= 2:
        if args[1] in ("-", "–", "to") and len(args) >= 4:
            return f"{args[0]}–{args[2]} {args[3]}"
        return f"{args[0]} {args[1].replace('C', '°C') if args[1] == 'C' else args[1].replace('F', '°F') if args[1] == 'F' else args[1]}"
    if name in ("nowrap", "small", "big") and args:
        return args[0]
    return ""


def plain(text: str) -> str:
    text = re.sub(r"</?\s*br\s*/?\s*>", "; ", text, flags=re.I)
    text = re.sub(r"<!--.*?-->|<ref[^>]*/>|<ref[^>]*>.*?</ref>|<gallery[^>]*>.*?</gallery>", "", text, flags=re.S)
    text = re.sub(r"\[\[(?:File|Image|Category):(?:[^\[\]]|\[\[[^\]]*\]\])*\]\]", "", text, flags=re.I)
    for _ in range(3):
        text = re.sub(r"\{\{([^{}]*)\}\}", template, text)
    text = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", text)
    text = re.sub(r"\[https?://\S+ ([^\]]*)\]", r"\1", text)
    text = re.sub(r"\[https?://\S+\]|<[^>]+>|'{2,}|__[A-Z]+__", "", text)
    return re.sub(r"\s+", " ", html.unescape(text)).strip()


def section(text: str, names: str) -> str:
    out: list[str] = []
    level = 0
    for line in text.split("\n"):
        heading = re.match(r"^(={2,5})\s*(.*?)\s*\1\s*$", line.strip())
        if heading:
            depth, title = len(heading.group(1)), plain(heading.group(2)).lower()
            if level and depth <= level:
                level = 0
            if not level and re.search(names, title):
                level = depth
                continue
        if level:
            out.append(line)
    return "\n".join(out)


def table_rows(block: str) -> list[list[str]]:
    rows, cells = [], []
    for line in block.split("\n"):
        line = line.strip()
        if line.startswith(("{|", "|}", "|+")):
            continue
        if line.startswith("|-"):
            rows.append(cells)
            cells = []
        elif line.startswith(("|", "!")):
            for cell in re.split(r"\|\||!!", line[1:]):
                cell = re.sub(r"^\s*(?:style|align|colspan|rowspan|class|width|scope|data-sort-value)\s*=[^|\[{]*\|", "", cell)
                cells.append(plain(cell))
    rows.append(cells)
    return [r for r in rows if any(r)]


def ingredients(text: str) -> list[dict]:
    block = section(text, r"ingredient")
    out: list[dict] = []
    for table in re.findall(r"^\{\|.*?^\|\}", block, flags=re.S | re.M):
        rows = table_rows(table)
        if len(rows) < 2:
            continue
        head = [h.lower() for h in rows[0]]
        for row in rows[1:]:
            if len(row) < 2 or not row[0] or row[0].lower().startswith(("total", "ingredient")):
                continue
            amounts = [c for i, c in enumerate(row[1:], 1)
                       if c and c not in ("—", "-", "–") and not (i < len(head) and "%" in head[i])]
            out.append({"text": row[0] + (": " + " / ".join(amounts) if amounts else "")})
    block = re.sub(r"^\{\|.*?^\|\}", "", block, flags=re.S | re.M)
    for line in block.split("\n"):
        line = line.strip()
        sub = re.match(r"^={3,5}\s*(.*?)\s*={3,5}$", line)
        if sub or line.startswith(";"):
            name = plain(sub.group(1) if sub else line[1:])
            if name:
                out.append({"group": name})
        elif line.startswith(("*", "#", ":")):
            item = plain(line.lstrip("*#: "))
            if item:
                out.append({"text": item})
    while out and "group" in out[-1]:
        out.pop()
    return out


def method(text: str) -> list[str]:
    block = section(text, r"procedure|method|instruction|direction|preparation|^steps")
    steps = []
    for line in block.split("\n"):
        line = line.strip()
        if not line or line.startswith(("=", "{|", "|", "!", "__")):
            continue
        item = plain(line.lstrip("*#:; "))
        if len(item) > 3:
            steps.append(item)
    return steps


def summary_fields(text: str) -> dict:
    match = re.search(r"\{\{\s*recipe ?summary(.*?)\n?\}\}", text, flags=re.S | re.I)
    if not match:
        return {}
    body = re.sub(r"\[\[[^\]]*\]\]", lambda m: m.group(0).replace("|", "\x00"), match.group(1))
    fields = {}
    for part in body.split("|"):
        if "=" in part:
            key, value = part.split("=", 1)
            fields[key.strip().lower()] = value.replace("\x00", "|").strip()
    return fields


# ---- screening and tags -------------------------------------------------------------------------------------

def words(pattern: str) -> re.Pattern:
    return re.compile(rf"\b(?:{pattern})(?:e?s)?\b", re.I)


NOT_VEGETARIAN = words(
    "meat|beef|pork|bacon|ham|sausage|salami|pepperoni|prosciutto|pancetta|chorizo|lamb|mutton|goat meat|veal|venison|(?:beef|pork|lamb|turkey) mince|"
    "chicken|turkey|duck|goose|quail|pheasant|poultry|rabbit|steak|ground round|brisket|oxtail|tripe|liver|kidney|"
    "lard|suet|tallow|drippings? fat|(?:tbsp|tablespoons?|g|oz) (?:of )?dripping|schmaltz|bone|marrow|gelatine?|fish|salmon|tuna|cod|anchov[a-z]*|sardine|mackerel|herring|trout|"
    "tilapia|haddock|halibut|snapper|catfish|eel|shark|prawn|shrimp|crab|crabmeat|lobster|crayfish|crawfish|oyster|mussel|clam|"
    "scallop|squid|calamari|octopus|snail|frog|caviar|roe|seafood|shellfish|worcestershire|bonito|dashi|katsuobushi|"
    "biltong|jerky|nigiri|sashimi|stockfish|ponmo|kpomo|offal|giblets|trotter|sirloin|tenderloin|spare ?rib|kielbasa|bratwurst|wiener|gammon|haggis|surimi|belacan|terasi|nam pla|ikan bilis|isinglass|"
    "egg|yolk|albumen|meringue|mayonnaise|mayo|aioli|frankfurter|hot dog|meatball|spam|foie gras|escargot|insect|cricket")
# phrases that contain one of the words above but are not animal flesh or egg
VEGETARIAN_PHRASES = re.compile(
    r"\b(?:vegan|vegetarian|veggie|plant[- ]based|meatless|eggless|egg[- ]free|mock|soy|soya|tofu|seitan|imitation)[- ]+"
    r"(?:\w+[- ]+)?(?:meat\w*|beef|pork|bacon|ham|sausage\w*|chicken|turkey|steak\w*|mince|mayonnaise|mayo|aioli|fish|egg\w*|duck|gelatine?|worcestershire(?: sauce)?)"
    r"|\b(?:oyster mushroom\w*|egg ?plants?|egg[- ]free|egg(?:s)? (?:substitute|replacer|replacement)\w*|no eggs?|"
    r"beef(?:steak)? tomato\w*|hen of the woods|chicken of the woods|lion'?s mane|coconut meat|meat of (?:the|a) \w+|"
    r"duck sauce|kidney(?: or (?:other )?\w*)? beans?|kidney,? or other beans?|bone[- ]dry|chick ?peas?|meat (?:substitute|alternative)\w*|without (?:any )?meat)", re.I)
NOT_FOOD_TITLE = words("dog|cat food|pet|play ?dough|soap|bird ?seed|bait|glue|paint|slime|placenta")

DAIRY = words("milk|butter|buttermilk|ghee|cream|cheese|yogh?urt|curd|dahi|paneer|whey|casein|khoa|khoya|mawa|mascarpone|"
              "ricotta|mozzarella|parmesan|cheddar|feta|halloumi|kefir|custard|ice[- ]cream|half[- ]and[- ]half|quark|labneh")
PLANT_MILK = re.compile(r"\b(?:coconut|soy|soya|almond|oat|rice|cashew|hemp|plant|non[- ]dairy|vegan|dairy[- ]free)[- ]+"
                        r"(?:based[- ]+)?(?:milk|butter|cream|cheese|yogh?urt|curd)s?\b|\b(?:peanut|cocoa|shea|apple|sunflower|seed|nut|"
                        r"sesame|pumpkin) butter\b|\bcream of tartar\b|\bbutter(?:nut| ?beans?| lettuce)\b", re.I)
HONEY = words("honey")
UNSURE_VEGAN = words("stock|broth|bouillon|margarine|sauce|pesto|chocolate|bread|bun|roll|pasta|noodle|pastry|dough|wrap|"
                     "tortilla|cake|biscuit|cookie|cracker|dressing|gravy|soup mix|seasoning|sugar|wine|beer|food colou?ring|shortening|candy|marshmallow")
ALCOHOL = words("wine|beer|rum|vodka|whisk(?:e)?y|brandy|gin|tequila|liqueur|sake|mirin|sherry|champagne|vermouth|cognac|bourbon|kahlua|amaretto")
ALLERGEN_WORDS = {
    "milk": DAIRY,
    "gluten": words("wheat|flour|maida|atta|semolina|sooji|suji|rava|barley|rye|bread|breadcrumb|bun|pasta|spaghetti|macaroni|noodle|"
                    "couscous|bulgur|seitan|spelt|farro|soy sauce|pastry|tortilla|pita|naan|roti|cracker|biscuit|beer|malt"),
    "peanut": words("peanut|groundnut"),
    "tree nuts": words("almond|cashew|walnut|pecan|pistachio|hazelnut|macadamia|brazil nut|pine nut|chestnut|praline|marzipan|nutella|mixed nuts?|nuts"),
    "soy": words("soy|soya|tofu|tempeh|edamame|miso|tamari"),
    "sesame": words("sesame|tahini|gingelly|hummus|halva"),
    "mustard": words("mustard"),
}
NOT_WHEAT_FLOUR = re.compile(r"\b(?:rice|chickpea|gram|besan|corn|maize|almond|coconut|millet|ragi|jowar|bajra|buckwheat|oat|potato|tapioca|soy|"
                             r"teff|sorghum|cassava|plantain|gluten[- ]free)[- ]+(?:flour|bread|pasta|noodle)s?\b|\bcorn ?starch\b", re.I)
COMPOUND = words("stock|broth|bouillon|sauce|curry powder|curry paste|seasoning|spice mix|masala|pesto|dressing|mix|margarine|chocolate|"
                 "pastry|dough|bread|pasta|noodle|sprinkles|food colou?ring|extract|flavou?ring|shortening")
CUISINES = {
    "Indian": "Indian|Gujarati|Punjabi|Bengali|South Indian|North Indian|Kerala|Tamil|Maharashtrian|Goan|Rajasthani|Kashmiri|Hyderabadi|Karnataka|Andhra",
    "Pakistani": "Pakistani", "Bangladeshi": "Bangladeshi", "Sri Lankan": "Sri Lankan", "Nepali": "Nepali|Nepalese",
    "Chinese": "Chinese|Sichuan|Cantonese|Hunan", "Japanese": "Japanese", "Korean": "Korean", "Thai": "Thai", "Vietnamese": "Vietnamese",
    "Indonesian": "Indonesian", "Malaysian": "Malaysian", "Filipino": "Filipino",
    "Italian": "Italian", "French": "French", "Spanish": "Spanish", "Portuguese": "Portuguese", "Greek": "Greek", "German": "German",
    "British": "British|English|Scottish|Welsh", "Irish": "Irish", "Eastern European": "Polish|Russian|Ukrainian|Hungarian|Romanian|Czech|Lithuanian",
    "Middle Eastern": "Middle Eastern|Arab|Lebanese|Turkish|Iranian|Persian|Israeli|Syrian|Iraqi",
    "African": "African|Nigerian|Ghanaian|Kenyan|Ethiopian|Moroccan|Egyptian|South African|Algerian|Tunisian|Cameroon\\w*",
    "Caribbean": "Caribbean|Jamaican|Cuban|Trinidad\\w*|Haitian|Puerto Rican", "Mexican": "Mexican",
    "Latin American": "Latin American|Peruvian|Brazilian|Argentin\\w*|Colombian|Chilean|Venezuelan", "North American": "American|Canadian|Southern U\\.?S\\.?\\w*|United States",
}
MEALS = {
    "Breakfast": r"breakfast|pancake|porridge", "Soup": r"soups?\b|stew", "Salad": r"salads?\b", "Snack": r"snack|appeti[sz]er|starter|finger food",
    "Main dish": r"main course|main dish|entr[ée]e|curr(?:y|ies)|dinner|lunch|casserole|pasta|rice recipes|noodle|stir[- ]fr|dal recipes|biryani|pizza|burger",
    "Side dish": r"side dish", "Bread": r"bread recipes|flatbread", "Dessert": r"dessert|cake|sweets|cookie|pie recipes|pudding|confection|candy|ice[- ]cream",
    "Drink": r"beverage|drink|cocktail|smoothie|juice", "Sauce or dip": r"sauce|dips?\b|spread|chutney|condiment|pickle|dressing|spice mix",
}
INGREDIENT_TAGS = {
    "Uses pulses or legumes": words("lentil|dal|dhal|dahl|chickpea|chana|kidney bean|black bean|white bean|bean|mung|moong|rajma|pigeon pea|toor|urad|split pea|besan|gram flour|soybean"),
    "Uses tofu, tempeh or paneer": words("tofu|tempeh|paneer|seitan"),
    "Uses whole grains": words("whole[- ]wheat|whole[- ]grain|wholemeal|brown rice|oats?|oatmeal|quinoa|millet|ragi|jowar|bajra|barley|bulgur|buckwheat|wild rice"),
    "Uses leafy greens": words("spinach|kale|chard|collard|amaranth leaves|fenugreek leaves|methi|palak|lettuce|cabbage|mustard greens"),
    "Uses nuts or seeds": words("almond|cashew|walnut|pecan|pistachio|hazelnut|peanut|sesame|flax|chia|sunflower seed|pumpkin seed|poppy seed"),
    "Uses vegetables": words("onion|tomato|potato|carrot|pea|pepper|capsicum|eggplant|aubergine|brinjal|cauliflower|broccoli|okra|zucchini|courgette|pumpkin|squash|mushroom|spinach|cabbage|beetroot|radish|cucumber|celery|leek|corn"),
    "Uses avocado": words("avocado"),
    "Uses berries": words("strawberr[a-z]*|blueberr[a-z]*|raspberr[a-z]*|blackberr[a-z]*|cranberr[a-z]*|mulberr[a-z]*|gooseberr[a-z]*"),
    "Uses olive oil": words("olive oil"),
    "Uses fruit": words("apple|banana|mango|orange|lemon juice|lime juice|strawberr[a-z]*|berr[a-z]*|pineapple|coconut|date|raisin|fig|apricot|peach|pear|plum|grape|papaya|guava|melon"),
}
HEALTH_CLAIM = re.compile(r"\b(?:health\w*|cure\w*|heal\w*|medicin\w*|diabet\w*|cholesterol|immun\w*|detox\w*|weight|slimming|"
                          r"nutritious|source of|rich in|packed with|superfood|disease|cancer|digesti\w*|remedy)\b", re.I)


def screen(title: str, lines: list[str], steps: list[str]) -> str | None:
    text = VEGETARIAN_PHRASES.sub(" ", " . ".join([title, *lines, *steps]))
    found = NOT_VEGETARIAN.search(text)
    return found.group(0).lower() if found else None


# What an animal word found by the screen is. Anything not listed here counts as "other animal product".
ANIMALS = {
    "egg": words("egg|yolk|albumen|meringue|mayonnaise|mayo|aioli"),
    "chicken": words("chicken"),
    "other poultry": words("turkey|duck|goose|quail|pheasant|poultry"),
    "fish": words("fish|salmon|tuna|cod|anchov[a-z]*|sardine|mackerel|herring|trout|tilapia|haddock|halibut|snapper|catfish|eel|"
                  "shark|caviar|roe|bonito|dashi|katsuobushi|stockfish|worcestershire|nam pla|surimi|ikan bilis|isinglass|"
                  "sashimi|nigiri"),
    "seafood": words("prawn|shrimp|crab|crabmeat|lobster|crayfish|crawfish|oyster|mussel|clam|scallop|squid|calamari|octopus|"
                     "seafood|shellfish|belacan|terasi"),
    "red meat": words("beef|pork|bacon|ham|sausage|salami|pepperoni|prosciutto|pancetta|chorizo|lamb|mutton|goat meat|veal|"
                      "venison|steak|brisket|oxtail|sirloin|tenderloin|spare ?rib|kielbasa|bratwurst|wiener|gammon|frankfurter|"
                      "hot dog|meatball|spam|biltong|jerky|ground round|(?:beef|pork|lamb) mince"),
}
PROCESSED_MEAT = words("bacon|ham|sausage|salami|pepperoni|prosciutto|pancetta|chorizo|frankfurter|hot dog|spam|kielbasa|"
                       "bratwurst|wiener|gammon|jerky|biltong")


def animals(title: str, lines: list[str], steps: list[str]) -> list[str]:
    """The kinds of animal food named. Empty only when the vegetarian screen finds nothing."""
    text = VEGETARIAN_PHRASES.sub(" ", " . ".join([title, *lines, *steps]))
    kinds = set()
    for match in NOT_VEGETARIAN.finditer(text):
        kinds.add(next((name for name, pattern in ANIMALS.items() if pattern.fullmatch(match.group(0))), "other animal product"))
    return sorted(kinds)


OPTIONAL_LINE = re.compile(r"\(\s*optional\s*\)|[,;:–-]\s*optional\s*$|^\s*optional\b", re.I)
VEGETABLE_STOCK = re.compile(r"\bor (?:a )?(?:vegetable|veg) (?:stock|broth)\b|\b(?:vegetable|veg) (?:stock|broth) or\b", re.I)
CONDITIONAL = re.compile(r"\b(?:optional(?:ly)?|if using|if desired|if you (?:like|want|wish|prefer|are using)|(?:vegetable|veg) (?:stock|broth))\b", re.I)


def variant(title: str, lines: list[str], steps: list[str]) -> dict | None:
    """A version with less animal food, only where the recipe itself offers it: every line naming that food is marked
    optional or offers vegetable stock instead, the title does not name it, and every method sentence that names it is
    conditional. None otherwise."""
    everything = set(animals(title, lines, steps))
    if not everything or animals(title, [], []):
        return None
    leave_out, instead, kept = [], [], set()
    for line in lines:
        found = animals("", [line], [])
        if not found:
            continue
        if OPTIONAL_LINE.search(line):
            leave_out.append(line)
        elif VEGETABLE_STOCK.search(line):
            instead.append(line)
        else:
            kept.update(found)
    if kept - {"egg"} or not everything - kept or not (leave_out or instead):
        return None
    for step in steps:
        for sentence in re.split(r"(?<=[.!?])\s+", step):
            if set(animals("", [], [sentence])) - kept and not CONDITIONAL.search(sentence):
                return None
    return {"animal": sorted(kept), "leave_out": leave_out, "use_vegetable_stock": instead}


REGIONS = {"Bengali": "bengali", "Punjabi": "punjabi?", "Gujarati": "gujarati", "Maharashtrian": "maharashtrian?",
           "Kerala": "kerala|malabar", "Tamil": "tamil|chettinad", "Goan": "goan?", "Kashmiri": "kashmiri?",
           "Rajasthani": "rajasthani?", "Andhra": "andhra|telugu", "Hyderabadi": "hyderabadi?", "Karnataka": "karnataka|udupi|mangalorean"}


def regions(categories: list[str], title: str, lead: str) -> list[str]:
    """Indian regions the page's category, title or opening paragraph names."""
    if "Indian" not in cuisines(categories):
        return []
    text = " . ".join([*categories, title, lead])
    return [name for name, pattern in REGIONS.items() if re.search(rf"\b(?:{pattern})\b", text, re.I)]


def dietary(lines: list[str], steps: list[str]) -> list[str]:
    text = PLANT_MILK.sub(" ", " . ".join([*lines, *steps]))
    tags = ["Vegetarian"]
    if not (DAIRY.search(text) or HONEY.search(text)):
        unsure = UNSURE_VEGAN.search(" . ".join(lines))
        tags.append("Vegan status not confirmed" if unsure else "Vegan")
    return tags


def description(text: str) -> str:
    lead = re.split(r"^==", text, maxsplit=1, flags=re.M)[0]
    lead = re.sub(r"^\{\|.*?^\|\}", "", lead, flags=re.S | re.M)
    for _ in range(3):
        lead = re.sub(r"\{\{[^{}]*\}\}", "", lead)
    paragraphs = [plain(p) for p in re.split(r"\n\s*\n", lead)]
    body = next((p for p in paragraphs if len(p) > 40 and "|" not in p[:30]), "")
    kept = [s for s in re.split(r"(?<=[.!?])\s+", body) if s and not HEALTH_CLAIM.search(s)]
    out = ""
    for sentence in kept:
        if out and len(out) + len(sentence) > 420:
            break
        out = (out + " " + sentence).strip()
    return out


def cuisines(categories: list[str]) -> list[str]:
    joined = [c for c in categories if not c.lower().startswith("recipes using")]
    out = [name for name, pattern in CUISINES.items()
           if any(re.match(rf"(?:{pattern}) (?:recipes|cuisine)", c, re.I) for c in joined)]
    return [c for c in out if not (c == "African" and "North American" in out and "African recipes" not in joined)]


def south_indian(categories: list[str], title: str, lead: str) -> bool:
    """Only when the page's category, title or opening paragraph says so."""
    return bool(re.search(r"south[- ]indian|\b(?:tamil|kerala|karnataka|andhra|telugu|kannada|udupi|chettinad|hyderabadi)\b",
                          " . ".join([*categories, title, lead]), re.I))


def north_indian(categories: list[str], title: str, lead: str) -> bool:
    """An Indian recipe whose category, title or opening paragraph names a northern region."""
    return "Indian" in cuisines(categories) and bool(re.search(
        r"north[- ]indian|\b(?:punjabi?|kashmiri?|rajasthani?|haryanvi|awadhi|mughlai)\b", " . ".join([*categories, title, lead]), re.I))


def meals(categories: list[str], summary_category: str, title: str) -> list[str]:
    haystack = " | ".join([c for c in categories if not c.lower().startswith("recipes using")] + [summary_category, title])
    return [name for name, pattern in MEALS.items() if re.search(pattern, haystack, re.I)]


def minutes(text: str) -> int | None:
    """Total minutes only when the page's time is unambiguous."""
    text = text.lower().replace("½", ".5")
    if not text or re.search(r"[-–+]|\bto\b|overnight|day|prep|cook|bak|chill|marinat|soak", text):
        return None
    hours = re.search(r"(\d+(?:\.\d+)?)\s*h(?:ou)?rs?\b", text)
    mins = re.search(r"(\d+)\s*(?:m|min|mins|minutes?)\b", text)
    total = (float(hours.group(1)) * 60 if hours else 0) + (int(mins.group(1)) if mins else 0)
    return int(total) or None


def photo_name(text: str, fields: dict) -> str | None:
    for source in (fields.get("image", ""), text):
        for match in re.finditer(r"(?:File|Image):([^|\]\n{}]+?\.(?:jpe?g|png))", source, re.I):
            return "File:" + " ".join(match.group(1).replace("_", " ").split())
        bare = re.match(r"^([^|\[\]{}]+?\.(?:jpe?g|png))$", source.strip(), re.I)
        if bare:
            return "File:" + " ".join(bare.group(1).replace("_", " ").split())
    return None


def parse(page: dict) -> tuple[dict | None, str | None]:
    """(recipe, None) or (None, reason it was left out)."""
    text, title = page.get("text", ""), page["title"].removeprefix("Cookbook:")
    if not text or text.lstrip().upper().startswith("#REDIRECT"):
        return None, "no page text or redirect"
    if NOT_FOOD_TITLE.search(title):
        return None, "not a food for people"
    items, steps = ingredients(text), method(text)
    lines = [i["text"] for i in items if "text" in i]
    if len(lines) < 2:
        return None, "incomplete: fewer than two ingredients"
    if not steps:
        return None, "incomplete: no preparation steps"
    groups = [i["group"] for i in items if "group" in i]
    animal = animals(title, lines + groups, steps)
    fields = summary_fields(text)
    categories = [c for c in page["categories"] if c != "Recipes"]
    joined = " . ".join(lines)
    allergen_text = {name: (PLANT_MILK if name == "milk" else NOT_WHEAT_FLOUR).sub(" ", joined)
                     if name in ("milk", "gluten") else joined for name in ALLERGEN_WORDS}
    time_text, servings = plain(fields.get("time", "")), plain(fields.get("servings", "") or fields.get("yield", ""))
    missing = [label for label, value in (("cooking time", time_text), ("servings", servings)) if not value]
    if not any(re.search(r"\d|½|¼|¾|⅓|⅔", line) for line in lines):
        missing.append("ingredient quantities")
    elif any(not re.search(r"\d|½|¼|¾|⅓|⅔|pinch|taste|as needed|few|handful|dash", line, re.I) for line in lines):
        missing.append("some ingredient quantities")
    allergens = [name for name, p in ALLERGEN_WORDS.items() if p.search(allergen_text[name])]
    allergens += [name for name, kind in (("egg", "egg"), ("fish", "fish"), ("shellfish", "seafood")) if kind in animal]
    if not animal:
        diet = dietary(lines, steps)
    else:
        diet = ["Contains egg"] if animal == ["egg"] else ["Non-vegetarian"]
    lead = description(text)
    return {
        "id": "WB-" + str(page["revid"]),
        "title": title,
        "description": lead,
        "ingredients": items,
        "steps": steps,
        "time_text": time_text or None,
        "total_minutes": minutes(time_text),
        "servings": servings or None,
        "cuisines": cuisines(categories) + (["South Indian"] if south_indian(categories, title, lead) else [])
                    + (["North Indian"] if north_indian(categories, title, lead) else []) + regions(categories, title, lead),
        "meals": meals(categories, plain(fields.get("category", "")), title),
        "diet": diet,
        "animal": animal,
        "variant": variant(title, lines + groups, steps),
        "processed_meat": bool(animal) and bool(PROCESSED_MEAT.search(VEGETARIAN_PHRASES.sub(" ", joined))),
        "ingredient_tags": [t for t, p in INGREDIENT_TAGS.items() if p.search(PLANT_MILK.sub(" ", joined))]
                           + [label for kind, label in (("egg", "Uses eggs"), ("chicken", "Uses chicken"), ("fish", "Uses fish"),
                                                        ("seafood", "Uses seafood"), ("red meat", "Uses red meat")) if kind in animal]
                           + [label for word, label in (("salmon", "Uses salmon"), ("almonds?", "Uses almonds"), ("walnuts?", "Uses walnuts"))
                              if re.search(rf"\b{word}\b", joined, re.I)],
        "allergens": allergens,
        "unknown_contents": sorted({m.group(0).lower() for line in lines for m in COMPOUND.finditer(line)}),
        "contains_alcohol": bool(ALCOHOL.search(re.sub(r"\b(?:wine|rice wine|sherry) vinegar\b|\bginger beer\b", " ", joined, flags=re.I))),
        "missing": missing,
        "photo_file": photo_name(text, fields),
        "source": {
            "name": "Wikibooks Cookbook", "page_title": page["title"],
            "url": "https://en.wikibooks.org/wiki/" + urllib.parse.quote(page["title"].replace(" ", "_")),
            "history_url": "https://en.wikibooks.org/w/index.php?action=history&title=" + urllib.parse.quote(page["title"].replace(" ", "_")),
            "revision": page["revid"], "revised": page["timestamp"][:10],
            "authors": "Wikibooks contributors (see page history)", "licence": TEXT_LICENCE["name"], "licence_url": TEXT_LICENCE["url"],
            "changes": "Text extracted from wiki markup; templates and links removed; description shortened.",
        },
    }, None


# ---- photos -------------------------------------------------------------------------------------------------

FREE = re.compile(r"^(?:cc0|cc[- ]by(?:[- ]sa)?[- ]\d(?:\.\d)?(?:[- ][a-z]{2,})?|public domain|pd\b|attribution$)", re.I)
AI = re.compile(r"ai[- ]generated|artificial intelligence|midjourney|dall[- ·]?e\b|stable diffusion|generative", re.I)


def licence_check(meta: dict) -> tuple[dict | None, str | None]:
    value = lambda key: plain(str((meta.get(key) or {}).get("value", "")))
    name, artist, credit = value("LicenseShortName"), value("Artist"), value("Credit")
    if not FREE.match(name) or re.search(r"\b(?:nc|nd)\b", name, re.I):
        return None, f"licence not accepted: {name or 'none stated'}"
    if AI.search(" ".join([value("Categories"), value("ImageDescription"), value("ObjectName"), artist, credit])):
        return None, "marked as AI-generated"
    if name.lower().startswith("cc") and not name.lower().startswith("cc0") and not (artist or credit):
        return None, "attribution licence with no creator stated"
    return {"licence": name, "licence_url": value("LicenseUrl") or None,
            "creator": artist or credit or "not stated", "credit": credit or None}, None


def images() -> None:
    IMAGES.mkdir(parents=True, exist_ok=True)
    names = sorted({r["photo_file"] for r in load_recipes() if r["photo_file"]})
    store = ROOT / "photos.json"
    photos = json.loads(store.read_text(encoding="utf-8")) if store.exists() else {}
    todo = [n for n in names if n not in photos]
    for start in range(0, len(todo), 40):
        batch = todo[start:start + 40]
        infos, renamed = {}, {}
        for data in api(action="query", titles="|".join(batch), prop="imageinfo",
                        iiprop="url|extmetadata|mime", iiurlwidth="500"):
            query = data.get("query", {})
            renamed.update({n["to"]: n["from"] for n in query.get("normalized", [])})
            for p in query.get("pages", []):
                if p.get("imageinfo"):
                    infos[renamed.get(p["title"], p["title"])] = p["imageinfo"][0]
        for name in batch:
            info = infos.get(name)
            if not info:
                photos[name] = {"rejected": "file not found"}
                continue
            record, reason = licence_check(info.get("extmetadata", {}))
            if reason:
                photos[name] = {"rejected": reason}
                continue
            local = f"p{len(photos):05d}." + ("png" if info["mime"] == "image/png" else "jpg")
            try:
                (IMAGES / local).write_bytes(get(info.get("thumburl") or info["url"]))
            except (RuntimeError, urllib.error.HTTPError) as error:
                print("download failed", name, error)
                continue
            photos[name] = {**record, "file": local, "page_url": info["descriptionurl"], "retrieved": date.today().isoformat()}
            time.sleep(1.0)
        store.write_text(json.dumps(photos, indent=1, ensure_ascii=False), encoding="utf-8")
        print(start + len(batch), "of", len(todo), flush=True)


# ---- build --------------------------------------------------------------------------------------------------

def load_recipes() -> list[dict]:
    return [json.loads(line) for line in (ROOT / "recipes.jsonl").read_text(encoding="utf-8").splitlines()]


def build() -> None:
    raw = json.loads((RAW / "pages.json").read_text(encoding="utf-8"))
    store, review = ROOT / "photos.json", ROOT / "photo_review.json"
    photos = json.loads(store.read_text(encoding="utf-8")) if store.exists() else {}
    rejected_by_eye = json.loads(review.read_text(encoding="utf-8"))["rejected"] if review.exists() else {}
    recipes, left_out, titles = [], Counter(), set()
    for name in sorted(raw["pages"]):
        recipe, reason = parse(raw["pages"][name])
        if reason:
            left_out[reason] += 1
            continue
        if recipe["title"].lower() in titles:
            left_out["duplicate title"] += 1
            continue
        titles.add(recipe["title"].lower())
        photo = photos.get(recipe["photo_file"] or "")
        recipe["photo"] = photo if photo and "file" in photo and photo["file"] not in rejected_by_eye else None
        recipe["source"]["retrieved"] = raw["retrieved"]
        recipes.append(recipe)
    (ROOT / "recipes.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in recipes), encoding="utf-8")
    used = {r["photo"]["file"] for r in recipes if r["photo"]}
    report = {
        "built": date.today().isoformat(), "retrieved": raw["retrieved"], "pages_read": len(raw["pages"]),
        "recipes": len(recipes), "left_out": dict(left_out),
        "with_photo": sum(bool(r["photo"]) for r in recipes), "distinct_photos": len(used),
        "photo_named_on_page": sum(bool(r["photo_file"]) for r in recipes),
        "photos_rejected": dict(Counter(p["rejected"] for p in photos.values() if "rejected" in p)),
        "photos_rejected_on_review": len(rejected_by_eye),
        "photo_licences": dict(Counter(r["photo"]["licence"] for r in recipes if r["photo"])),
        "cuisine": dict(Counter(c for r in recipes for c in r["cuisines"]).most_common()),
        "cuisine_not_stated": sum(not r["cuisines"] for r in recipes),
        "meal": dict(Counter(m for r in recipes for m in r["meals"]).most_common()),
        "meal_not_stated": sum(not r["meals"] for r in recipes),
        "diet": dict(Counter(d for r in recipes for d in r["diet"])),
        "animal": dict(Counter(a for r in recipes for a in r["animal"]).most_common()),
        "missing": dict(Counter(m for r in recipes for m in r["missing"])),
        "no_total_minutes": sum(r["total_minutes"] is None for r in recipes),
        "nutrition_totals": 0,
    }
    (ROOT / "report.json").write_text(json.dumps(report, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(report, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    {"fetch": fetch, "build": build, "images": images}[sys.argv[1]]()
