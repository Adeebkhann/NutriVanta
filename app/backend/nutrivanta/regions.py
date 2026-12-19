"""Regional classification. A recipe's source label is kept as it is; a region is added only with evidence, and generic
"Indian" stays distinct from any specific region.

Zones follow the Zonal Councils' grouping of the labels the library really carries. Central India (Madhya Pradesh,
Chhattisgarh) and the cities Bhopal and Malwa have no recipe labels, so they match nothing and are reported as unmatched.
"""
import re

SOUTH_INDIAN = {"South Indian", "Tamil", "Kerala", "Andhra", "Karnataka", "Hyderabadi"}
ZONES = {
    "north": {"North Indian", "Punjabi", "Kashmiri", "Rajasthani"},
    "east": {"Bengali"},
    "west": {"Gujarati", "Maharashtrian", "Goan"},
    "south": SOUTH_INDIAN,
    "central": set(),
}
# Words that mark a dish as South Indian by name. Used only for a dish whose source label is no more specific than "Indian".
SOUTH_NAME = re.compile(r"\b(?:sambh?ar|rasam|dosa|dosai|idli|idly|uttapam|uthappam|vada|pongal|vangibhat|bisi bele bath|"
                        r"madras|keralan?|chettinad|andhra|hyderabadi|appam|avial|poriyal|kootu|thoran|payasam)\b", re.I)
GENERIC = {"Indian"}


def zone_labels(name: str, known: set[str]) -> set[str]:
    """Library labels in the zone a person named ("West", "West Indian", "Western India"), or the label itself."""
    key = re.sub(r"\b(?:indian?|cuisine|region)\b", "", name.lower()).strip(" -,")
    key = {"northern": "north", "southern": "south", "eastern": "east", "western": "west"}.get(key, key)
    return ZONES.get(key, set()) & known


def south_by_name(recipe: dict) -> bool:
    """Evidence is the dish name, and only when the source label is just "Indian" (a more specific label is trusted)."""
    labels = set(recipe["cuisines"])
    return bool(labels) and labels <= GENERIC | {"Indian"} and "Indian" in labels and bool(SOUTH_NAME.search(recipe["title"]))
