"""Finds freely licensed Wikimedia Commons photos of the kinds of dish in NutriVanta's keto collection.

    python fetch_keto_photos.py search <folder>              # candidates for review, written to <folder>
    python fetch_keto_photos.py accept <folder> picks.json   # picks: {"recipe title": candidate number}

A photo is only ever accepted by a person or reviewer looking at it. It shows the kind of dish, not NutriVanta's recipe
as cooked, and the application says so.
"""
from __future__ import annotations

import json
import shutil
import sys
import time
from datetime import date
from pathlib import Path

import build_keto_collection as keto
import build_recipe_library as library

QUERIES = {
    "Paneer bhurji with capsicum": "paneer bhurji", "Palak paneer": "palak paneer",
    "Paneer tikka with curd marinade": "paneer tikka", "Cauliflower rice with paneer and coriander": "cauliflower rice",
    "Tofu and capsicum stir-fry": "tofu stir fry peppers", "Mushroom paneer masala": "mushroom paneer curry",
    "Zucchini noodles with walnut basil sauce": "zucchini noodles pesto", "Avocado walnut salad": "avocado walnut salad",
    "Chia coconut pudding with raspberries": "chia pudding raspberries", "Paneer, avocado and lettuce salad": "paneer salad",
    "Palak tofu": "palak tofu", "Cabbage and paneer stir-fry": "cabbage paneer sabzi", "Spinach almond soup": "spinach soup",
    "Curd bowl with almonds and strawberries": "yogurt almonds strawberries", "Broccoli and mozzarella bake": "broccoli cheese bake",
    "Green beans with coconut": "beans thoran", "Egg bhurji": "egg bhurji", "Masala omelette with spinach": "spinach omelette",
    "Egg and avocado salad": "egg avocado salad", "Egg curry with coconut milk": "egg curry",
    "Tandoori-style chicken tikka": "chicken tikka", "Creamy chicken curry": "chicken curry cream",
    "Grilled salmon avocado salad": "salmon avocado salad", "Mustard-oil fish fry": "Bengali fish fry",
    "Garlic butter prawns": "garlic butter shrimp", "Chicken palak": "palak chicken", "Lamb keema with capsicum": "keema curry",
    "Chicken and avocado salad": "chicken avocado salad", "Salmon with broccoli and almonds": "salmon broccoli plate",
    "Prawn coconut curry": "prawn coconut curry",
}
PER_DISH = 3


def search(folder: Path) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    found: dict[str, list] = {}
    for title, *_ in keto.DISHES:
        title = title.replace(" with mint-free curd marinade", " with curd marinade")
        data = next(library.api(action="query", generator="search", gsrsearch=f"{QUERIES[title]} filetype:bitmap", gsrnamespace="6",
                                gsrlimit="12", prop="imageinfo", iiprop="url|extmetadata|mime", iiurlwidth="500"))
        pages = sorted(data.get("query", {}).get("pages", []), key=lambda p: p.get("index", 0))
        found[title] = []
        for page in pages:
            info = (page.get("imageinfo") or [None])[0]
            if not info or info["mime"] not in ("image/jpeg", "image/png"):
                continue
            record, reason = library.licence_check(info.get("extmetadata", {}))
            if reason:
                continue
            local = f"{len(found):02d}_{len(found[title])}." + ("png" if info["mime"] == "image/png" else "jpg")
            (folder / local).write_bytes(library.get(info.get("thumburl") or info["url"]))
            found[title].append({**record, "local": local, "name": page["title"], "page_url": info["descriptionurl"]})
            time.sleep(1.0)
            if len(found[title]) == PER_DISH:
                break
        print(len(found), title, len(found[title]), flush=True)
    (folder / "candidates.json").write_text(json.dumps(found, indent=1, ensure_ascii=False), encoding="utf-8")


def accept(folder: Path, picks: Path) -> None:
    found = json.loads((folder / "candidates.json").read_text(encoding="utf-8"))
    store = keto.OUT / "photos.json"
    chosen = {}
    for number, (title, index) in enumerate(json.loads(picks.read_text(encoding="utf-8")).items()):
        candidate = dict(found[title][index])
        local = candidate.pop("local")
        candidate["file"] = f"nv{number:03d}{Path(local).suffix}"
        shutil.copyfile(folder / local, library.IMAGES / candidate["file"])
        chosen[title] = {**candidate, "retrieved": date.today().isoformat(), "shows": "this kind of dish, not this recipe as cooked"}
    store.write_text(json.dumps(chosen, indent=1, ensure_ascii=False), encoding="utf-8")
    keto.build()


if __name__ == "__main__":
    if sys.argv[1] == "search":
        search(Path(sys.argv[2]))
    else:
        accept(Path(sys.argv[2]), Path(sys.argv[3]))
