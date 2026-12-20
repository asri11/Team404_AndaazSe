"""Pure helper functions for formatting and editing Andaaz Se recipes."""

from __future__ import annotations

import copy
from fractions import Fraction
import json
import re


DIETARY_TAG_OPTIONS = [
    "Vegetarian",
    "Vegan",
    "Dairy-Free",
    "Nut-Free",
    "Gluten-Free",
    "Low-Sugar",
    "Jain (No Onion/Garlic)",
]

ALLERGY_OPTIONS = [
    "Dairy",
    "Peanuts",
    "Tree Nuts",
    "Gluten",
    "Soy",
    "Sesame",
    "Garlic",
    "Onion",
]

SPICE_LEVEL_OPTIONS = [
    "As Filmed",
    "Mild",
    "Medium",
    "Spicy",
    "Extra Spicy",
]

OIL_LEVEL_OPTIONS = [
    "As Filmed",
    "Less Oil / Lighter",
    "Normal",
    "Rich",
]

SALT_LEVEL_OPTIONS = [
    "As Filmed",
    "Low Salt",
    "Normal",
]


def default_my_touch_prefs() -> dict:
    """Return a fresh default preferences dictionary for Layer 2 ('My Touch')."""
    return {
        "dietary_tags": [],
        "allergies": [],
        "allergy_other": "",
        "spice_level": "As Filmed",
        "oil_level": "As Filmed",
        "salt_level": "As Filmed",
        "target_servings": 0,  # 0 means keep original servings
        "pantry_substitutes": "",
    }


def has_active_preferences(prefs: dict | None) -> bool:
    """Return True if the user has customized any My Touch preference."""
    if not prefs:
        return False
    return bool(
        prefs.get("dietary_tags")
        or prefs.get("allergies")
        or str(prefs.get("allergy_other", "")).strip()
        or prefs.get("spice_level", "As Filmed") != "As Filmed"
        or prefs.get("oil_level", "As Filmed") != "As Filmed"
        or prefs.get("salt_level", "As Filmed") != "As Filmed"
        or (prefs.get("target_servings") or 0) > 0
        or str(prefs.get("pantry_substitutes", "")).strip()
    )


def summarize_preferences(prefs: dict | None) -> list[str]:
    """Return concise human-readable pills describing active My Touch preferences."""
    if not prefs:
        return []
    pills: list[str] = []
    for tag in prefs.get("dietary_tags") or []:
        pills.append(str(tag))
    for alg in prefs.get("allergies") or []:
        pills.append(f"No {alg}")
    other = str(prefs.get("allergy_other", "")).strip()
    if other:
        for part in re.split(r"[,;\n]+", other):
            cleaned = part.strip()
            if cleaned:
                pills.append(f"Avoid: {cleaned}")
    spice = prefs.get("spice_level", "As Filmed")
    if spice and spice != "As Filmed":
        pills.append(f"Spice: {spice}")
    oil = prefs.get("oil_level", "As Filmed")
    if oil and oil != "As Filmed":
        pills.append(f"Oil: {oil}")
    salt = prefs.get("salt_level", "As Filmed")
    if salt and salt != "As Filmed":
        pills.append(f"Salt: {salt}")
    target_servings = prefs.get("target_servings") or 0
    if target_servings > 0:
        pills.append(f"Servings: {target_servings}")
    pantry = str(prefs.get("pantry_substitutes", "")).strip()
    if pantry:
        pills.append("Pantry swaps set")
    return pills


def apply_quantity_edits(
    recipe: dict,
    edits: dict[int, dict[str, str]],
    removed_indices: set[int] | None = None,
) -> dict:
    """Return a copy of `recipe` with user-edited quantities/units applied.

    Args:
        recipe: Normalized recipe dictionary.
        edits: Mapping from ingredient index -> {"quantity": str, "unit": str}.
        removed_indices: Optional set of ingredient indices to exclude.
    """
    updated = copy.deepcopy(recipe)
    ingredients = updated.get("ingredients") or []
    removed = removed_indices or set()

    for idx, change in edits.items():
        if 0 <= idx < len(ingredients):
            new_qty = change.get("quantity", ingredients[idx].get("quantity", "")).strip()
            new_unit = change.get("unit", ingredients[idx].get("unit", "")).strip()
            old_qty = str(ingredients[idx].get("quantity", "")).strip()
            old_unit = str(ingredients[idx].get("unit", "")).strip()

            ingredients[idx]["quantity"] = new_qty
            ingredients[idx]["unit"] = new_unit
            if new_qty != old_qty or new_unit != old_unit:
                ingredients[idx]["edited_by_user"] = True

    if removed:
        updated["ingredients"] = [
            item for idx, item in enumerate(ingredients) if idx not in removed
        ]

    return updated


def get_ingredient_confidence_status(item: dict) -> tuple[str, str]:
    """Classify an ingredient as confirmed, estimated, or needs_confirmation."""
    if item.get("edited_by_user") or not item.get("uncertain"):
        return ("confirmed", "Confirmed")

    qty = str(item.get("quantity", "")).strip()
    unit = str(item.get("unit", "")).strip().lower()
    if (
        item.get("needs_confirmation")
        or not qty
        or "to taste" in unit
        or "pinch" in unit
        or "swaad" in unit
    ):
        return ("needs_confirmation", "Needs confirmation")

    return ("estimated", "Estimated")


def count_uncertain_ingredients(recipe: dict) -> int:
    """Return how many ingredients are marked as uncertain/estimated."""
    ingredients = recipe.get("ingredients") or []
    return sum(1 for item in ingredients if item.get("uncertain"))


def format_ingredient_line(item: dict) -> str:
    """Format a single ingredient dict into a human-readable line."""
    qty = str(item.get("quantity", "")).strip()
    unit = str(item.get("unit", "")).strip()
    name = str(item.get("name", "")).strip()

    measure = " ".join(part for part in (qty, unit) if part)
    prefix = f"{measure} {name}".strip() if measure else name

    tags = []
    if item.get("edited_by_user"):
        tags.append("confirmed")
    elif item.get("uncertain"):
        tags.append("estimated")

    if tags:
        return f"{prefix} ({', '.join(tags)})"
    return prefix


def recipe_to_markdown(recipe: dict) -> str:
    """Convert a recipe dictionary into clean Markdown for download/copy."""
    lines: list[str] = []
    title = recipe.get("title") or "Untitled Recipe"
    lines.append(f"# {title}")
    lines.append("")

    description = (recipe.get("description") or "").strip()
    if description:
        lines.append(description)
        lines.append("")

    lines.append(
        f"- **Servings:** {recipe.get('servings', 'Not specified')}"
    )
    lines.append(
        f"- **Prep Time:** {recipe.get('prep_time', 'Not specified')}"
    )
    lines.append(
        f"- **Cook Time:** {recipe.get('cook_time', 'Not specified')}"
    )
    layer_label = recipe.get("layer_label")
    if layer_label:
        lines.append(f"- **View:** {layer_label}")
    lines.append("")

    unclear_steps = recipe.get("unclear_steps") or []
    if unclear_steps:
        lines.append("## Flagged / Unclear Details (As Filmed)")
        for note in unclear_steps:
            lines.append(f"- ⚠️ {note}")
        lines.append("")

    layer_changes = recipe.get("layer_changes") or []
    if layer_changes:
        lines.append("## What Changed from Original (Layer 1)")
        for change in layer_changes:
            lines.append(
                f"- **{change.get('ingredient', 'Recipe')}** ({change.get('category', 'Adjusted')}): "
                f"{change.get('from', '')} → {change.get('to', '')} — {change.get('reason', '')}"
            )
        lines.append("")

    lines.append("## Ingredients")
    ingredients = recipe.get("ingredients") or []
    if ingredients:
        for item in ingredients:
            lines.append(f"- {format_ingredient_line(item)}")
    else:
        lines.append("- No ingredients listed.")
    lines.append("")

    lines.append("## Instructions")
    steps = recipe.get("steps") or []
    if steps:
        for idx, step in enumerate(steps, start=1):
            lines.append(f"{idx}. {step}")
    else:
        lines.append("1. No steps listed.")
    lines.append("")

    tips = recipe.get("tips") or []
    if tips:
        lines.append("## Notes & Tips")
        for tip in tips:
            lines.append(f"- {tip}")
        lines.append("")

    return "\n".join(lines).strip() + "\n"


def recipe_to_json(recipe: dict) -> str:
    """Serialize a recipe dictionary to formatted JSON."""
    return json.dumps(recipe, indent=2, ensure_ascii=False)


def safe_filename_slug(title: str) -> str:
    """Turn a recipe title into a safe lowercase filename stem."""
    cleaned = re.sub(r"[^a-zA-Z0-9]+", "-", (title or "recipe").lower()).strip("-")
    return cleaned or "recipe"


# ---------------------------------------------------------------------------
# Scaling, Timers & Visual Cues
# ---------------------------------------------------------------------------


def parse_base_servings(servings_str: str) -> float | None:
    """Extract a numeric base serving count from strings like '3–4 servings' or '2 cups'."""
    text = str(servings_str or "").strip()
    if not text:
        return None
    range_match = re.search(r"(\d+(?:\.\d+)?)\s*[-–—to]+\s*(\d+(?:\.\d+)?)", text, re.IGNORECASE)
    if range_match:
        low = float(range_match.group(1))
        high = float(range_match.group(2))
        if low > 0 and high > 0:
            return round((low + high) / 2, 2)
    single_match = re.search(r"(\d+(?:\.\d+)?)", text)
    if single_match:
        val = float(single_match.group(1))
        return val if val > 0 else None
    return None


def _parse_qty_number(token: str) -> float | None:
    """Parse an integer, decimal, or simple fraction string like '1/2' or '1 1/2'."""
    cleaned = token.strip()
    if not cleaned:
        return None
    mixed = re.fullmatch(r"(\d+)\s+(\d+)/(\d+)", cleaned)
    if mixed:
        whole, num, den = int(mixed.group(1)), int(mixed.group(2)), int(mixed.group(3))
        if den == 0:
            return None
        return whole + num / den
    frac = re.fullmatch(r"(\d+)/(\d+)", cleaned)
    if frac:
        num, den = int(frac.group(1)), int(frac.group(2))
        if den == 0:
            return None
        return num / den
    try:
        return float(cleaned)
    except ValueError:
        return None


def _format_scaled_number(val: float) -> str:
    """Format a scaled quantity cleanly (friendly kitchen fractions where exact)."""
    if val <= 0:
        return "0"
    if abs(val - round(val)) < 0.04:
        return str(int(round(val)))
    friendly_fracs = [
        (0.25, "1/4"),
        (0.33, "1/3"),
        (0.5, "1/2"),
        (0.67, "2/3"),
        (0.75, "3/4"),
    ]
    whole = int(val)
    remainder = val - whole
    for target, label in friendly_fracs:
        if abs(remainder - target) < 0.055:
            return f"{whole} {label}".strip() if whole > 0 else label
    frac = Fraction(val).limit_denominator(4)
    if frac.denominator in (2, 4) and abs(float(frac) - val) < 0.04:
        w, rem = divmod(frac.numerator, frac.denominator)
        if w > 0 and rem > 0:
            return f"{w} {rem}/{frac.denominator}"
    return f"{val:.1f}".rstrip("0").rstrip(".")


def scale_quantity(qty_str: str, scale_factor: float) -> str:
    """Scale numeric/fractional quantities while preserving non-numeric andaaz cues."""
    raw = str(qty_str or "").strip()
    if not raw or abs(scale_factor - 1.0) < 1e-6:
        return raw

    range_match = re.fullmatch(r"(\d+(?:\.\d+)?)\s*([-–—])\s*(\d+(?:\.\d+)?)", raw)
    if range_match:
        low = float(range_match.group(1)) * scale_factor
        high = float(range_match.group(3)) * scale_factor
        sep = range_match.group(2)
        return f"{_format_scaled_number(low)}{sep}{_format_scaled_number(high)}"

    num = _parse_qty_number(raw)
    if num is not None:
        return _format_scaled_number(num * scale_factor)

    return raw


_TIMER_PATTERN = re.compile(
    r"(\d+(?:\.\d+)?)(?:\s*(?:[-–—]|to)\s*(\d+(?:\.\d+)?))?\s*"
    r"(hours?|hrs?|hr|minutes?|mins?|min|seconds?|secs?|sec)\b",
    re.IGNORECASE,
)

_VISUAL_CUE_PATTERN = re.compile(
    r"(until\s+[^.;,]+)",
    re.IGNORECASE,
)


def extract_visual_cues(step_text: str) -> list[str]:
    """Extract 'until ...' visual/sensory cooking cues from a step."""
    cues: list[str] = []
    for match in _VISUAL_CUE_PATTERN.finditer(str(step_text or "")):
        cue = match.group(1).strip()
        if cue and cue not in cues:
            cues.append(cue)
    return cues


def extract_step_timers(step_text: str) -> list[dict]:
    """Detect actionable cooking timers and accompanying visual cues inside a step."""
    text = str(step_text or "")
    cues = extract_visual_cues(text)
    primary_cue = cues[0] if cues else ""

    timers: list[dict] = []
    for match in _TIMER_PATTERN.finditer(text):
        low = float(match.group(1))
        high = float(match.group(2)) if match.group(2) else None
        unit_raw = match.group(3).lower()

        if unit_raw.startswith(("h",)):
            multiplier = 3600
            unit_label = "hr" if (high or low) <= 1 else "hrs"
        elif unit_raw.startswith("m"):
            multiplier = 60
            unit_label = "min" if (high or low) <= 1 else "mins"
        else:
            multiplier = 1
            unit_label = "sec" if (high or low) <= 1 else "secs"

        duration_val = high if high is not None else low
        seconds = max(1, int(round(duration_val * multiplier)))
        if high is not None:
            label = f"{_format_scaled_number(low)}–{_format_scaled_number(high)} {unit_label}"
        else:
            label = f"{_format_scaled_number(low)} {unit_label}"

        timers.append(
            {
                "label": label,
                "seconds": seconds,
                "cue": primary_cue,
            }
        )
    return timers


def collect_unclear_items(recipe: dict) -> list[str]:
    """Gather explicit unclear/missing steps plus key unmeasured ingredients for Layer 1."""
    flagged: list[str] = []
    for note in recipe.get("unclear_steps") or []:
        text = str(note).strip()
        if text and text not in flagged:
            flagged.append(text)

    for item in recipe.get("ingredients") or []:
        status_key, _ = get_ingredient_confidence_status(item)
        if status_key == "needs_confirmation":
            phrase = str(item.get("original_phrase") or "").strip()
            name = str(item.get("name") or "Ingredient").strip()
            msg = (
                f"{name}: exact measurement not specified"
                + (f' (heard: "{phrase}")' if phrase else "")
                + " — confirm before saving."
            )
            if msg not in flagged:
                flagged.append(msg)
    return flagged


# ---------------------------------------------------------------------------
# Layer 2: "My Touch" Personalization & Adaptation Engine
# ---------------------------------------------------------------------------


def _parse_pantry_substitutes(raw_text: str) -> list[tuple[str, str]]:
    """Parse user pantry substitution notes like 'ghee -> olive oil, no ginger'."""
    swaps: list[tuple[str, str]] = []
    if not raw_text or not raw_text.strip():
        return swaps

    parts = re.split(r"[,;\n]+", raw_text)
    for part in parts:
        chunk = part.strip()
        if not chunk:
            continue
        arrow = re.match(r"(.+?)\s*(?:->|→|=)\s*(.+)", chunk)
        if arrow:
            swaps.append((arrow.group(1).strip().lower(), arrow.group(2).strip()))
            continue
        replace_match = re.match(
            r"(?:replace|swap|sub(?:stitute)?)\s+(.+?)\s+(?:with|for|using)\s+(.+)",
            chunk,
            re.IGNORECASE,
        )
        if replace_match:
            swaps.append((replace_match.group(1).strip().lower(), replace_match.group(2).strip()))
            continue
        no_match = re.match(r"(?:no|skip|without|omit)\s+(.+)", chunk, re.IGNORECASE)
        if no_match:
            swaps.append((no_match.group(1).strip().lower(), ""))
    return swaps


def _replace_text_case_preserving(text: str, old_term: str, new_term: str) -> str:
    """Replace whole-word occurrences of old_term in step prose cleanly."""
    if not old_term or not new_term:
        return text
    pattern = re.compile(rf"\b{re.escape(old_term)}\b", re.IGNORECASE)
    return pattern.sub(new_term, text)


def _apply_ingredient_swap(
    item: dict,
    orig_name: str,
    replacement: str,
    reason: str,
    changelog: list[dict],
    category: str = "Dietary / Allergy",
    note: str | None = None,
) -> str:
    """Update an ingredient item in place and log the swap to changelog."""
    item["name"] = replacement
    item["note"] = note if note is not None else reason
    item["adapted_tag"] = "Swapped"
    changelog.append(
        {
            "category": category,
            "ingredient": orig_name,
            "from": orig_name,
            "to": replacement,
            "reason": reason,
        }
    )
    return replacement.lower()


def adapt_recipe_my_touch(
    base_recipe: dict,
    prefs: dict | None,
) -> tuple[dict, list[dict]]:
    """Produce Layer 2 ('My Touch') adapted recipe + explicit changelog from Layer 1."""
    adapted = copy.deepcopy(base_recipe)
    adapted["layer"] = "adapted"
    adapted["layer_label"] = "Layer 2 · My Touch Adapted Recipe"

    prefs = prefs or default_my_touch_prefs()
    dietary_set = {str(t).strip().lower() for t in (prefs.get("dietary_tags") or [])}
    allergy_set = {str(a).strip().lower() for a in (prefs.get("allergies") or [])}
    allergy_other_raw = str(prefs.get("allergy_other") or "").strip()
    custom_allergens = [
        p.strip().lower() for p in re.split(r"[,;\n]+", allergy_other_raw) if p.strip()
    ]

    is_vegan = "vegan" in dietary_set
    is_jain = "jain (no onion/garlic)" in dietary_set
    is_vegetarian = is_vegan or is_jain or "vegetarian" in dietary_set
    is_dairy_free = is_vegan or "dairy-free" in dietary_set or "dairy" in allergy_set
    is_nut_free = (
        "nut-free" in dietary_set
        or "peanuts" in allergy_set
        or "tree nuts" in allergy_set
        or any("nut" in a for a in custom_allergens)
    )
    is_gluten_free = "gluten-free" in dietary_set or "gluten" in allergy_set
    is_low_sugar = "low-sugar" in dietary_set
    avoid_garlic = is_jain or "garlic" in allergy_set or "garlic" in custom_allergens
    avoid_onion = is_jain or "onion" in allergy_set or "onion" in custom_allergens

    spice_level = str(prefs.get("spice_level") or "As Filmed")
    oil_level = str(prefs.get("oil_level") or "As Filmed")
    salt_level = str(prefs.get("salt_level") or "As Filmed")
    target_servings = int(prefs.get("target_servings") or 0)
    pantry_swaps = _parse_pantry_substitutes(str(prefs.get("pantry_substitutes") or ""))

    changelog: list[dict] = []
    ingredients = adapted.get("ingredients") or []
    steps = list(adapted.get("steps") or [])
    tips = list(adapted.get("tips") or [])
    step_replacements: list[tuple[str, str]] = []

    # 1. Serving size scaling
    base_servings_str = str(adapted.get("servings") or "")
    base_servings_num = parse_base_servings(base_servings_str)
    scale_factor = 1.0
    if target_servings > 0 and base_servings_num and base_servings_num > 0:
        scale_factor = target_servings / base_servings_num
        if abs(scale_factor - 1.0) >= 0.05:
            unit_word = "cups" if "cup" in base_servings_str.lower() else "servings"
            new_servings_str = f"{target_servings} {unit_word}"
            adapted["servings"] = new_servings_str
            changelog.append(
                {
                    "category": "Scaling",
                    "ingredient": "Yield / Servings",
                    "from": base_servings_str or "Original",
                    "to": new_servings_str,
                    "reason": f"Scaled quantities ×{scale_factor:.2f} for your kitchen.",
                }
            )
    elif target_servings > 0:
        adapted["servings"] = f"{target_servings} servings"
        changelog.append(
            {
                "category": "Scaling",
                "ingredient": "Yield / Servings",
                "from": base_servings_str or "Not specified",
                "to": f"{target_servings} servings",
                "reason": "Base serving count was unclear; adjust quantities proportionally.",
            }
        )

    # 2. Apply swaps & taste tweaks to each ingredient
    new_ingredients: list[dict] = []
    for raw_item in ingredients:
        item = copy.deepcopy(raw_item)
        orig_name = str(item.get("name", ""))
        orig_qty = str(item.get("quantity", ""))
        orig_unit = str(item.get("unit", ""))
        lower_name = orig_name.lower()
        item_changes: list[str] = []

        # Apply serving scaling first (if numeric)
        if abs(scale_factor - 1.0) >= 0.05 and orig_qty:
            scaled_qty = scale_quantity(orig_qty, scale_factor)
            if scaled_qty != orig_qty:
                item["quantity"] = scaled_qty
                item["adapted_tag"] = "Scaled"
                item_changes.append(f"Scaled {orig_qty} → {scaled_qty}")

        # Pantry swaps take highest priority
        pantry_matched = False
        removed_by_pantry = False
        for src, dest in pantry_swaps:
            if src and src in lower_name:
                pantry_matched = True
                if not dest:
                    changelog.append(
                        {
                            "category": "Pantry",
                            "ingredient": orig_name,
                            "from": f"{orig_qty} {orig_unit} {orig_name}".strip(),
                            "to": "Omitted",
                            "reason": "Removed per your pantry availability note.",
                        }
                    )
                    removed_by_pantry = True
                    break
                item["name"] = f"{dest}"
                item["note"] = f"Substituted for {orig_name} (your pantry swap)."
                item["adapted_tag"] = "Swapped"
                changelog.append(
                    {
                        "category": "Pantry",
                        "ingredient": orig_name,
                        "from": orig_name,
                        "to": dest,
                        "reason": "Your custom pantry substitute.",
                    }
                )
                step_replacements.append((orig_name.split("(")[0].strip().lower(), dest))
                lower_name = dest.lower()
                break

        if removed_by_pantry:
            continue

        # Dietary & allergy swaps (only if pantry didn't already replace this ingredient)
        if not pantry_matched:
            if is_vegetarian and any(k in lower_name for k in ("chicken stock", "chicken broth", "bone broth", "meat stock", "fish sauce")):
                replacement = "Vegetable broth" if "broth" in lower_name or "stock" in lower_name else "Tamari or vegan mushroom stir-fry sauce"
                reason = "Vegan / vegetarian swap for animal-based stock or sauce."
                lower_name = _apply_ingredient_swap(item, orig_name, replacement, reason, changelog)
                step_replacements.extend([("chicken stock", "vegetable broth"), ("chicken broth", "vegetable broth"), ("bone broth", "vegetable broth")])

            elif is_vegetarian and any(k in lower_name for k in ("chicken", "mutton", "lamb", "goat", "keema", "beef", "pork", "fish", "prawn", "shrimp", "seafood", "egg")):
                if "chicken" in lower_name:
                    replacement = "Soya chunks (rehydrated) or extra-firm tofu cubes" if is_vegan else "Paneer cubes or soya chunks"
                    step_target = "soya chunks / tofu" if is_vegan else "paneer / soya chunks"
                    step_replacements.extend([("boneless chicken", step_target), ("chicken pieces", step_target), ("chicken", step_target)])
                elif any(k in lower_name for k in ("mutton", "lamb", "goat", "keema", "beef", "pork")):
                    replacement = "Tender young jackfruit (kathal) or soya chunks"
                    for term in ("mutton", "lamb", "goat", "keema", "beef", "pork"):
                        step_replacements.append((term, "young jackfruit / soya chunks"))
                elif any(k in lower_name for k in ("fish", "prawn", "shrimp", "seafood")):
                    replacement = "Extra-firm tofu or crispy hearts of palm"
                    for term in ("prawns", "prawn", "shrimp", "fish"):
                        step_replacements.append((term, "tofu"))
                else:
                    replacement = "Silken tofu or flax egg (1 tbsp flaxseed + 3 tbsp water per egg)"
                    step_replacements.extend([("eggs", "flax egg / silken tofu"), ("egg", "flax egg / silken tofu")])

                reason = "Vegan protein swap." if is_vegan else "Vegetarian protein swap."
                lower_name = _apply_ingredient_swap(item, orig_name, replacement, reason, changelog)

            if is_dairy_free and any(k in lower_name for k in ("ghee", "clarified butter")):
                replacement = "Neutral cooking oil or coconut oil"
                lower_name = _apply_ingredient_swap(item, orig_name, replacement, "Dairy-free / vegan swap for ghee.", changelog)
                step_replacements.extend([("clarified butter", "oil"), ("ghee", "oil")])

            elif is_dairy_free and any(k in lower_name for k in ("khoya", "mawa", "chenna")):
                replacement = "Roasted melon-seed paste + coconut cream" if is_nut_free else "Almond flour + coconut cream paste"
                lower_name = _apply_ingredient_swap(item, orig_name, replacement, "Dairy-free / vegan swap for milk solids.", changelog)
                step_replacements.extend([("khoya", "nut/coconut paste"), ("mawa", "nut/coconut paste")])

            elif is_dairy_free and any(k in lower_name for k in ("malai", "heavy cream", "fresh cream", "cream")) and "coconut" not in lower_name and "oat" not in lower_name and "cashew" not in lower_name:
                replacement = "Coconut cream or oat cream" if is_nut_free else "Coconut cream or blended cashew cream"
                lower_name = _apply_ingredient_swap(item, orig_name, replacement, "Dairy-free / vegan swap for cream.", changelog)
                step_replacements.extend([("fresh cream", "coconut cream"), ("heavy cream", "coconut cream"), ("malai", "coconut cream"), ("cream", "coconut cream")])

            elif is_dairy_free and any(k in lower_name for k in ("curd", "dahi", "yogurt", "yoghurt", "chaas", "buttermilk")) and "coconut" not in lower_name and "soy" not in lower_name:
                replacement = "Unsweetened soy or coconut yogurt" if not any(k in lower_name for k in ("chaas", "buttermilk")) else "Unsweetened soy buttermilk"
                lower_name = _apply_ingredient_swap(item, orig_name, replacement, "Dairy-free / vegan swap for curd/yogurt.", changelog)
                step_replacements.extend([("dahi", "plant yogurt"), ("curd", "plant yogurt"), ("yogurt", "plant yogurt"), ("yoghurt", "plant yogurt"), ("buttermilk", "soy buttermilk"), ("chaas", "soy buttermilk")])

            elif is_dairy_free and any(k in lower_name for k in ("butter", "makkhan")) and "vegan" not in lower_name and "peanut" not in lower_name and "almond" not in lower_name and "cashew" not in lower_name:
                replacement = "Olive oil or vegan butter"
                lower_name = _apply_ingredient_swap(item, orig_name, replacement, "Dairy-free / vegan swap for butter.", changelog)
                step_replacements.extend([("makkhan", "vegan butter / oil"), ("butter", "vegan butter / oil")])

            elif is_dairy_free and any(k in lower_name for k in ("paneer", "cottage cheese")):
                replacement = "Extra-firm tofu, cubed"
                lower_name = _apply_ingredient_swap(item, orig_name, replacement, "Dairy-free / vegan swap for paneer.", changelog)
                step_replacements.extend([("cottage cheese", "extra-firm tofu"), ("paneer", "extra-firm tofu")])

            elif is_dairy_free and any(k in lower_name for k in ("cheese", "cheddar", "mozzarella", "parmesan")) and "vegan" not in lower_name:
                replacement = "Vegan cheese or nutritional yeast"
                lower_name = _apply_ingredient_swap(item, orig_name, replacement, "Dairy-free / vegan swap for cheese.", changelog)
                step_replacements.append(("cheese", "vegan cheese"))

            elif is_dairy_free and any(k in lower_name for k in ("milk", "doodh")) and not any(p in lower_name for p in ("coconut", "oat", "soy", "almond", "cashew", "plant")):
                if "condensed" in lower_name:
                    replacement = "Sweetened condensed coconut milk"
                else:
                    replacement = "Oat milk or soy milk" if is_nut_free else "Oat milk or unsweetened almond milk"
                reason = (
                    "Dairy-free & nut-free swap (avoided almond milk)."
                    if is_nut_free
                    else "Dairy-free / vegan swap for dairy milk."
                )
                lower_name = _apply_ingredient_swap(item, orig_name, replacement, reason, changelog)
                step_replacements.extend([("doodh", "plant milk"), ("milk", "oat milk" if is_nut_free else "plant milk")])

            if is_vegan and any(k in lower_name for k in ("honey", "shahad")):
                replacement = "Maple syrup or date syrup"
                lower_name = _apply_ingredient_swap(item, orig_name, replacement, "Vegan swap for honey.", changelog)
                step_replacements.extend([("shahad", "maple syrup"), ("honey", "maple syrup")])

            if is_nut_free and any(k in lower_name for k in ("almond", "cashew", "peanut", "walnut", "pistachio")):
                replacement = "Roasted sunflower or melon seeds (magaz)"
                item["name"] = replacement
                item["note"] = "Nut-free creamy/crunchy substitute."
                item["adapted_tag"] = "Swapped"
                changelog.append(
                    {
                        "category": "Allergy",
                        "ingredient": orig_name,
                        "from": orig_name,
                        "to": replacement,
                        "reason": "Nut-free allergy safety swap.",
                    }
                )
                lower_name = replacement.lower()

            if is_gluten_free and ("hing" in lower_name or "asafoetida" in lower_name):
                item["name"] = f"{orig_name} (certified gluten-free / rice-flour compounded)"
                item["note"] = "Standard hing often contains wheat flour; use gluten-free hing."
                item["adapted_tag"] = "Swapped"
                changelog.append(
                    {
                        "category": "Allergy",
                        "ingredient": orig_name,
                        "from": orig_name,
                        "to": "Gluten-free hing",
                        "reason": "Avoids wheat-flour binder in commercial hing.",
                    }
                )

            if is_gluten_free and "soy sauce" in lower_name:
                replacement = "Gluten-free tamari"
                item["name"] = replacement
                item["adapted_tag"] = "Swapped"
                changelog.append(
                    {
                        "category": "Allergy",
                        "ingredient": orig_name,
                        "from": orig_name,
                        "to": replacement,
                        "reason": "Gluten-free swap.",
                    }
                )

            if avoid_garlic and "garlic" in lower_name:
                reason = "Jain / no-garlic preference." if is_jain else "Garlic allergy / avoidance."
                replacement = "Extra pinch of hing (asafoetida)" if not is_gluten_free else "Finely grated ginger (for aroma)"
                item["name"] = replacement
                item["note"] = f"Replaces {orig_name}."
                item["adapted_tag"] = "Swapped"
                changelog.append(
                    {
                        "category": "Dietary / Allergy",
                        "ingredient": orig_name,
                        "from": orig_name,
                        "to": replacement,
                        "reason": reason,
                    }
                )
                step_replacements.append(("garlic", "extra hing" if not is_gluten_free else "grated ginger"))
                lower_name = replacement.lower()

            if avoid_onion and "onion" in lower_name:
                reason = "Jain / no-onion preference." if is_jain else "Onion allergy / avoidance."
                replacement = "Finely diced tomato & fennel seeds"
                item["name"] = replacement
                item["note"] = f"Replaces {orig_name}."
                item["adapted_tag"] = "Swapped"
                changelog.append(
                    {
                        "category": "Dietary / Allergy",
                        "ingredient": orig_name,
                        "from": orig_name,
                        "to": replacement,
                        "reason": reason,
                    }
                )
                step_replacements.append(("onion", "diced tomato & fennel"))
                lower_name = replacement.lower()

            if is_low_sugar and any(k in lower_name for k in ("sugar", "jaggery", "honey")):
                cur_q = str(item.get("quantity", ""))
                new_q = scale_quantity(cur_q, 0.5) if _parse_qty_number(cur_q) else cur_q
                item["quantity"] = new_q
                item["note"] = "Halved for low-sugar preference (or use monk fruit / stevia to taste)."
                item["adapted_tag"] = "Adjusted"
                changelog.append(
                    {
                        "category": "Taste / Diet",
                        "ingredient": orig_name,
                        "from": f"{cur_q} {item.get('unit', '')}".strip(),
                        "to": f"{new_q} {item.get('unit', '')}".strip(),
                        "reason": "Low-sugar adjustment (reduced by 50%).",
                    }
                )

            # Custom free-text allergens not covered above
            for alg in custom_allergens:
                if alg and alg not in {"nut", "nuts", "garlic", "onion", "dairy", "gluten"} and alg in lower_name:
                    item["note"] = f"Flagged: matches your custom avoid list ('{alg}'). Omit or substitute."
                    item["adapted_tag"] = "Flagged"
                    changelog.append(
                        {
                            "category": "Allergy",
                            "ingredient": orig_name,
                            "from": orig_name,
                            "to": f"Check / omit ({alg})",
                            "reason": f"Matches your custom allergen '{alg}'.",
                        }
                    )

        # Taste: Spice level
        if spice_level != "As Filmed" and any(
            k in lower_name for k in ("chilli", "chili", "cayenne", "pepper", "mirch", "ginger")
        ):
            is_ginger = "ginger" in lower_name
            spice_mult_map = {
                "Mild": 0.5 if not is_ginger else 0.75,
                "Medium": 1.0,
                "Spicy": 1.5 if not is_ginger else 1.25,
                "Extra Spicy": 2.0 if not is_ginger else 1.5,
            }
            mult = spice_mult_map.get(spice_level, 1.0)
            if abs(mult - 1.0) > 0.01:
                cur_q = str(item.get("quantity", ""))
                new_q = scale_quantity(cur_q, mult)
                if new_q != cur_q:
                    item["quantity"] = new_q
                    item["adapted_tag"] = item.get("adapted_tag") or "Adjusted"
                    changelog.append(
                        {
                            "category": "Taste",
                            "ingredient": item["name"],
                            "from": f"{cur_q} {item.get('unit', '')}".strip(),
                            "to": f"{new_q} {item.get('unit', '')}".strip(),
                            "reason": f"Adjusted for {spice_level} spice preference.",
                        }
                    )

        # Taste: Oil / Ghee level
        if oil_level in {"Less Oil / Lighter", "Rich"} and any(
            k in lower_name for k in ("oil", "ghee", "butter")
        ):
            mult = 0.5 if oil_level == "Less Oil / Lighter" else 1.25
            cur_q = str(item.get("quantity", ""))
            new_q = scale_quantity(cur_q, mult)
            if new_q != cur_q:
                item["quantity"] = new_q
                item["adapted_tag"] = item.get("adapted_tag") or "Adjusted"
                changelog.append(
                    {
                        "category": "Taste",
                        "ingredient": item["name"],
                        "from": f"{cur_q} {item.get('unit', '')}".strip(),
                        "to": f"{new_q} {item.get('unit', '')}".strip(),
                        "reason": f"Adjusted for '{oil_level}' preference.",
                    }
                )

        # Taste: Salt level
        if salt_level == "Low Salt" and ("salt" in lower_name or "namak" in lower_name):
            cur_q = str(item.get("quantity", ""))
            new_q = scale_quantity(cur_q, 0.5)
            if new_q != cur_q:
                item["quantity"] = new_q
                item["note"] = "Reduced for low-salt cooking; brighten at the end with lemon juice."
                item["adapted_tag"] = item.get("adapted_tag") or "Adjusted"
                changelog.append(
                    {
                        "category": "Taste",
                        "ingredient": item["name"],
                        "from": f"{cur_q} {item.get('unit', '')}".strip(),
                        "to": f"{new_q} {item.get('unit', '')}".strip(),
                        "reason": "Halved for low-salt preference.",
                    }
                )

        new_ingredients.append(item)

    adapted["ingredients"] = new_ingredients

    # 3. Gently reflect key swaps in step wording and recipe title
    if is_vegetarian:
        title_str = str(adapted.get("title") or "")
        protein_label = "Tofu & Soya" if is_vegan else "Paneer & Soya"
        for meat_word in ("Chicken", "Mutton", "Lamb", "Goat", "Fish", "Prawn", "Prawns"):
            if re.search(rf"\b{meat_word}\b", title_str, flags=re.IGNORECASE):
                title_str = re.sub(rf"\b{meat_word}\b", protein_label, title_str, flags=re.IGNORECASE)
        if title_str != str(adapted.get("title") or ""):
            adapted["title"] = f"{title_str} ({'Vegan' if is_vegan else 'Vegetarian'})"

    if step_replacements:
        updated_steps = []
        # Apply longer phrases first so multi-word terms take precedence over single words.
        ordered_swaps = sorted(step_replacements, key=lambda pair: len(pair[0]), reverse=True)
        for s in steps:
            updated_s = s
            for old_t, new_t in ordered_swaps:
                updated_s = _replace_text_case_preserving(updated_s, old_t, new_t)
            updated_steps.append(updated_s)
        adapted["steps"] = updated_steps

    # 4. Append helpful adaptation tips
    if salt_level == "Low Salt":
        tips.append("My Touch tip: A squeeze of fresh lemon juice before serving enhances flavor with less salt.")
    if oil_level == "Less Oil / Lighter":
        tips.append("My Touch tip: Lower the flame while tempering spices in less oil so aromatics don't scorch.")
    if spice_level in {"Spicy", "Extra Spicy"}:
        tips.append(f"My Touch tip: For {spice_level.lower()} heat, slit chillies lengthwise or bloom a pinch of red chilli powder in the tadka.")
    if is_vegan or is_dairy_free:
        tips.append("My Touch tip: Keep heat gentle when simmering plant milk to prevent separation.")

    adapted["tips"] = tips
    adapted["layer_changes"] = changelog
    adapted["active_preferences"] = summarize_preferences(prefs)
    return adapted, changelog


# ---------------------------------------------------------------------------
# Mid-Cook "What if?" / Troubleshoot Q&A Helper
# ---------------------------------------------------------------------------


def answer_troubleshoot_question(
    question: str,
    recipe: dict,
    prefs: dict | None = None,
) -> str:
    """Provide practical, recipe-aware mid-cook troubleshooting answers."""
    q = str(question or "").strip()
    if not q:
        return "Ask any mid-cook question — e.g., too watery, too salty, scaling servings, or ingredient swaps."

    ql = q.lower()
    title = str(recipe.get("title") or "this recipe")
    ingredients = recipe.get("ingredients") or []
    base_servings_num = parse_base_servings(str(recipe.get("servings") or ""))

    # 1. Scaling question ("scale from 2 to 5", "for 5 servings", "double", "half")
    scale_pair = re.search(r"from\s+(\d+(?:\.\d+)?)\s+to\s+(\d+(?:\.\d+)?)", ql)
    scale_to = re.search(r"(?:for|to|make)\s+(\d+(?:\.\d+)?)\s*(?:servings?|people|cups?|portions?)", ql)
    target_factor: float | None = None
    scale_note = ""
    if scale_pair:
        src = float(scale_pair.group(1))
        dst = float(scale_pair.group(2))
        if src > 0 and dst > 0:
            target_factor = dst / src
            scale_note = f"Scaling **{title}** from {scale_pair.group(1)} → {scale_pair.group(2)} (×{target_factor:.2f})"
    elif scale_to and base_servings_num:
        dst = float(scale_to.group(1))
        if dst > 0:
            target_factor = dst / base_servings_num
            scale_note = f"Scaling **{title}** from ~{_format_scaled_number(base_servings_num)} → {scale_to.group(1)} servings (×{target_factor:.2f})"
    elif "double" in ql:
        target_factor = 2.0
        scale_note = f"Doubling **{title}** (×2)"
    elif "half" in ql or "halve" in ql:
        target_factor = 0.5
        scale_note = f"Halving **{title}** (×0.5)"

    if target_factor is not None:
        lines = [f"{scale_note}:"]
        for item in ingredients:
            name = item.get("name", "")
            qty = str(item.get("quantity", ""))
            unit = str(item.get("unit", ""))
            if any(k in name.lower() for k in ("salt", "namak", "chilli", "hing")):
                lines.append(f"- **{name}:** {scale_quantity(qty, target_factor)} {unit} *(taste and adjust gradually rather than scaling heat/salt strictly linearly)*")
            else:
                lines.append(f"- **{name}:** {scale_quantity(qty, target_factor)} {unit}".strip())
        lines.append("\nCooking time stays similar, though simmering/boiling liquids may take a few extra minutes.")
        return "\n".join(lines)

    # 2. Watery / thin
    if any(k in ql for k in ("watery", "thin", "runny", "too much water", "too liquid")):
        if "dal" in title.lower() or any("dal" in str(i.get("name", "")).lower() for i in ingredients):
            return (
                f"To thicken watery **{title}**:\n"
                "1. **Simmer uncovered** on medium-low for 5–8 minutes, stirring occasionally so steam escapes.\n"
                "2. **Mash a ladleful of dal** against the side of the pot to release natural starch — this thickens it instantly.\n"
                "3. Keep in mind dal naturally thickens as it cools for 5 minutes off the heat."
            )
        if "chai" in title.lower() or "tea" in title.lower():
            return (
                f"To make watery **{title}** richer:\n"
                "1. Simmer uncovered on low-medium heat for 2–3 extra minutes to reduce the water.\n"
                "2. Add a splash of milk (or oat milk if dairy-free) and an extra pinch of tea leaves, then bring to one gentle boil."
            )
        return (
            f"To fix a watery gravy/base in **{title}**:\n"
            "1. **Simmer uncovered** on medium heat for 5–10 minutes while stirring.\n"
            "2. **Mash solids** (onion, tomato, or lentils) slightly to release natural body.\n"
            "3. Or stir in a small slurry (1 tsp roasted besan or cornstarch mixed in 2 tbsp cold water) and simmer 2 minutes."
        )

    # 3. Too thick
    if any(k in ql for k in ("thick", "dry", "sticky", "stiff")):
        return (
            f"To loosen **{title}**: stir in **2–4 tbsp of hot water** (or warm milk/broth if appropriate) at a time "
            "over low heat until it reaches your preferred spoon-coating consistency. Taste once more for salt."
        )

    # 4. Too salty
    if "salt" in ql or "salty" in ql:
        return (
            f"Quick rescues for overly salty **{title}**:\n"
            "1. **Dilute with unsalted liquid:** add a splash of warm water (or milk/plant milk for creamy dishes).\n"
            "2. **Balance with acid or warmth:** squeeze a few drops of fresh lemon juice right before serving.\n"
            "3. **Add unsalted bulk:** a spoon of cooked lentils/rice or a halved raw potato simmered for 10 mins (then discarded) absorbs excess salt."
        )

    # 5. Too spicy
    if any(k in ql for k in ("spicy", "hot", "mirch", "chilli", "burn")):
        is_df = bool(prefs and ("Dairy-Free" in (prefs.get("dietary_tags") or []) or "Vegan" in (prefs.get("dietary_tags") or [])))
        dairy_tip = "a spoonful of coconut cream or oat milk" if is_df else "a spoonful of ghee, butter, yogurt, or cream"
        return (
            f"To tone down heat in **{title}**:\n"
            f"1. Stir in fat ({dairy_tip}) — it softens capsaicin heat.\n"
            "2. Add a squeeze of lemon juice or a tiny pinch of sugar/jaggery to balance the palate.\n"
            "3. Serve alongside plain steamed rice, curd/raita, or flatbread."
        )

    # 6. Burnt garlic / tadka / bottom scorching
    if any(k in ql for k in ("burn", "burnt", "scorched", "bitter")):
        return (
            "If the tadka or garlic browned too far: **do not stir the burnt bits into the pot.** "
            "Transfer the unburnt top layer to a clean vessel, and if the tadka itself burnt, quickly redo just the tempering "
            "on **low heat** (1 tsp oil/ghee + spices takes under 60 seconds) — a bitter tadka can overpower the whole dish."
        )

    # 7. Substitutes / allergies
    if any(k in ql for k in ("sub", "replace", "instead", "don't have", "dont have", "out of", "dairy", "vegan", "nut")):
        return (
            f"For ingredient swaps in **{title}**, switch to the **Layer 2 · My Touch** tab and enter your swap under "
            "**Available Pantry Substitutes** (for example: `ghee -> olive oil` or `milk -> oat milk`). "
            "Common quick rescues: ghee → neutral/coconut oil, milk → oat/soy milk, sugar → jaggery, fresh dhaniya → a pinch of kasuri methi."
        )

    # 8. Timing / doneness
    if any(k in ql for k in ("long", "done", "ready", "time", "whistle", "simmer", "boil")):
        steps = recipe.get("steps") or []
        cues = [c for s in steps for c in extract_visual_cues(s)]
        cue_text = "; ".join(f'"{c}"' for c in cues[:3]) if cues else "visual aroma, colour, and tender texture"
        return (
            f"Watch the visual cues rather than just the clock for **{title}**: {cue_text}. "
            "Use the built-in countdown timers in the **Cook-Along** steps above, and taste/check texture before turning off the heat."
        )

    # 9. General fallback grounded in recipe
    return (
        f"Here's a quick check for **{title}**:\n"
        f"- **Your question:** {q}\n"
        "- Adjust heat to **low–medium** while troubleshooting so nothing overcooks.\n"
        "- You can ask me about **watery/thick consistency**, **too salty/spicy**, **burnt tadka**, "
        "**scaling servings** (e.g., *'scale from 2 to 5 servings'*), or **substitutes**.\n"
        "- *(Tip: In Mock Mode this runs locally; connect your LLM backend in `backend_adapter.py` for open-ended chef Q&A.)*"
    )
