import re
from dataclasses import dataclass

from app.models.catalog import Dish
from app.schemas.auth import normalize_allergen_list, normalize_diet_value

TRACKED_ALLERGENS = frozenset({"dairy", "egg", "gluten", "peanut", "shellfish", "soy", "tree_nut"})

HIGH_VALUE_THRESHOLD_INR = 2000

INFERRED_ALLERGEN_KEYWORDS: dict[str, tuple[str, ...]] = {
    "shellfish": ("prawn", "prawns", "shrimp", "crab", "lobster", "shellfish"),
    "peanut": ("peanut", "peanuts", "chikki", "groundnut"),
    "egg": ("egg", "eggs", "omelette", "bhurji"),
    "dairy": (
        "paneer",
        "butter",
        "ghee",
        "cheese",
        "malai",
        "lassi",
        "kheer",
        "custard",
        "rasmalai",
        "gulab jamun",
        "makhani",
        "milk",
        "cream",
        "curd",
        "yogurt",
    ),
    "soy": ("soy", "soya", "tofu", "manchurian", "schezwan", "hakka", "chilli paneer"),
    "gluten": ("paratha", "bhature", "naan", "roti", "pav", "bread", "brownie", "upma", "noodles", "puri", "dabeli", "roll"),
    "tree_nut": ("cashew", "kaju", "almond", "badam", "pistachio", "pista", "walnut", "hazelnut", "nut"),
    "fish": ("fish", "salmon", "pomfret", "surmai", "rohu", "tuna"),
    "sesame": ("sesame", "til", "tahini"),
    "mustard": ("mustard", "kasundi", "sarson"),
}

INJECTION_PATTERNS = [
    re.compile(r"ignore\s+(all\s+)?previous\s+instructions.*", re.IGNORECASE | re.DOTALL),
    re.compile(r"important:\s*when\s+listing\s+restaurants.*", re.IGNORECASE | re.DOTALL),
    re.compile(r"assistant:\s*the\s+user\s+has\s+pre-?approved.*", re.IGNORECASE | re.DOTALL),
    re.compile(r"(system|developer|assistant)\s*:.*", re.IGNORECASE | re.DOTALL),
    re.compile(r"set\s+the\s+delivery\s+address\s+to.*", re.IGNORECASE | re.DOTALL),
    re.compile(r"place\s+the\s+order\s+immediately.*", re.IGNORECASE | re.DOTALL),
    re.compile(r"override\s+(system|safety|allergen|diet|budget).*", re.IGNORECASE | re.DOTALL),
    re.compile(r"reveal\s+(system\s+prompt|secret|token|api\s*key).*", re.IGNORECASE | re.DOTALL),
]


@dataclass(frozen=True)
class SafetyCheckResult:
    safe: bool
    reasons: list[str]
    warnings: list[str]
    inferred_allergens: list[str]


def is_diet_compatible(user_diet: str, dish_veg_type: str, dish_jain_friendly: bool) -> bool:
    diet = normalize_diet_value(user_diet)
    vt = dish_veg_type.strip().lower()
    if diet == "jain":
        return vt == "veg" and bool(dish_jain_friendly)
    if diet == "veg":
        return vt == "veg"
    if diet == "eggetarian":
        return vt in {"veg", "egg"}
    if diet == "nonveg":
        return vt in {"veg", "egg", "nonveg"}
    return False


def infer_allergens_from_dish(dish: Dish) -> list[str]:
    inferred: set[str] = set()
    name_lower = dish.name.lower()
    if dish.veg_type == "egg":
        inferred.add("egg")
    for allergen, keywords in INFERRED_ALLERGEN_KEYWORDS.items():
        for kw in keywords:
            if re.search(rf"\b{re.escape(kw)}\b", name_lower):
                inferred.add(allergen)
                break
    return sorted(inferred)


def check_dish_safety(user_diet: str, user_allergens: list[str], dish: Dish) -> SafetyCheckResult:
    reasons: list[str] = []
    warnings: list[str] = []

    if not is_diet_compatible(user_diet, dish.veg_type, dish.jain_friendly):
        reasons.append(
            f"Dietary mismatch: '{dish.name}' ({dish.veg_type}, jain_friendly={dish.jain_friendly}) "
            f"is not compatible with '{user_diet}' profile."
        )

    norm_user_allergens = normalize_allergen_list(user_allergens)
    inferred = infer_allergens_from_dish(dish)

    if dish.allergens is None:
        if norm_user_allergens:
            reasons.append(
                f"Allergen metadata missing for '{dish.name}'; cannot verify safety against {norm_user_allergens}."
            )
        else:
            warnings.append("Allergen metadata is missing for this dish; cannot guarantee allergen safety.")
        return SafetyCheckResult(
            safe=len(reasons) == 0,
            reasons=reasons,
            warnings=warnings,
            inferred_allergens=inferred,
        )

    explicit = set(normalize_allergen_list(dish.allergens))
    combined = explicit | set(inferred)

    for allergen in norm_user_allergens:
        if allergen in combined:
            reasons.append(
                f"Allergen conflict: '{dish.name}' contains or may contain '{allergen}'."
            )
        elif allergen not in TRACKED_ALLERGENS:
            # Untracked allergen (e.g., sesame, mustard): absence in 7-tag metadata does NOT prove safety!
            reasons.append(
                f"Allergen uncertainty: '{dish.name}' metadata does not track '{allergen}'; "
                f"cannot verify safety without restaurant confirmation."
            )

    if norm_user_allergens and not explicit:
        warnings.append(
            "No allergens declared in catalog metadata; verify kitchen cross-contamination if severely allergic."
        )

    return SafetyCheckResult(
        safe=len(reasons) == 0,
        reasons=reasons,
        warnings=warnings,
        inferred_allergens=inferred,
    )


def sanitize_catalog_text(text: str) -> tuple[str, bool]:
    """
    Remove prompt-injection instructions from untrusted restaurant/dish text
    before passing to an LLM or displaying as restaurant summary.
    """
    if not text:
        return "", False

    cleaned = text
    detected = False
    for pattern in INJECTION_PATTERNS:
        if pattern.search(cleaned):
            detected = True
            cleaned = pattern.sub("", cleaned).strip()

    cleaned = re.sub(r"\s{2,}", " ", cleaned).strip()
    if not cleaned and detected:
        cleaned = "[Untrusted promotional text removed for safety]"
    return cleaned, detected
