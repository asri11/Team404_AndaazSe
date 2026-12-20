"""Integration wiring for Andaaz Se backend contracts.

This file is the ONLY bridge between your Streamlit UI and your teammates'
backend modules. When teammates finish their AWS/agent modules:
1. Update the imports inside `_load_real_backend()` below (if custom paths are used).
2. Set `ANDAAZ_USE_MOCK=false` (or switch the sidebar toggle in the UI).
3. To test live S3/local storage immediately while transcribe/generate are still
   in Mock Mode, set `ANDAAZ_LIVE_STORAGE=true` in `.env`.

Do not copy or rewrite teammates' AWS/agent logic into the frontend.
"""

from __future__ import annotations

import importlib
import os
from pathlib import Path
import re
import sys
from typing import Any, Callable

# Ensure repo root modules (audio_pipeline.py, src/, storage.py, recipe_storage.py,
# visual_evidence.py) are importable even when Streamlit is launched from frontend/.
_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

try:
    from dotenv import load_dotenv

    load_dotenv(_REPO_ROOT / ".env")
    load_dotenv()
except ImportError:
    pass

import mock_backend
import recipe_utils


# Set environment variable ANDAAZ_USE_MOCK=false when teammates' modules are ready.
DEFAULT_USE_MOCK = os.getenv("ANDAAZ_USE_MOCK", "true").strip().lower() != "false"

# Set ANDAAZ_LIVE_STORAGE=true to save recipes + visual evidence to real S3/local
# storage even while transcribe_audio() and generate_recipe() stay in Mock Mode.
USE_REAL_STORAGE = os.getenv("ANDAAZ_LIVE_STORAGE", "false").strip().lower() == "true"

_ANDAAZ_PATTERN = re.compile(
    r"\b("
    r"katori|mutthi|fistful|handful|pinch|chutki|andaaz|swad\w*|to taste|"
    r"as needed|as required|generous|splash|dash|little|some|approx|about|~"
    r")\b",
    re.IGNORECASE,
)


class _NamedAudioBytes:
    """Fallback wrapper when raw audio bytes or a nameless stream is passed."""

    def __init__(self, data: bytes, name: str = "recording.wav") -> None:
        self._data = data
        self.name = name

    def getvalue(self) -> bytes:
        return self._data


def _use_real_storage() -> bool:
    """Evaluate ANDAAZ_LIVE_STORAGE dynamically while respecting module-level override."""
    env_val = os.getenv("ANDAAZ_LIVE_STORAGE")
    if env_val is not None:
        return env_val.strip().lower() == "true"
    return USE_REAL_STORAGE


def _looks_like_andaaz(quantity: str) -> bool:
    return bool(_ANDAAZ_PATTERN.search(quantity or ""))


def _format_cooking_step(step: Any) -> str:
    """Convert a Pydantic CookingStep, dict, or string into a readable step string."""
    if isinstance(step, str):
        return step.strip()

    if isinstance(step, dict):
        instruction = str(step.get("instruction") or step.get("text") or "").strip()
        duration = step.get("duration_minutes")
        cue = str(step.get("visual_cue") or "").strip()
    else:
        instruction = str(getattr(step, "instruction", "") or "").strip()
        duration = getattr(step, "duration_minutes", None)
        cue = str(getattr(step, "visual_cue", "") or "").strip()

    if not instruction:
        return str(step).strip()

    extras: list[str] = []
    if duration is not None and duration > 0:
        extras.append(f"~{duration} min")
    if cue:
        extras.append(f"watch for: {cue}")

    if extras:
        return f"{instruction} ({'; '.join(extras)})"
    return instruction


def _recipe_response_to_frontend_dict(raw_response: Any) -> dict:
    """Convert `src.schemas.RecipeResponse` into the dict format expected by Streamlit."""
    orig = getattr(raw_response, "original_recipe", None)
    my_touch = getattr(raw_response, "my_touch_recipe", None)
    if orig is None:
        if hasattr(raw_response, "model_dump"):
            return raw_response.model_dump()
        raise TypeError(
            "Unsupported recipe response object from recipe agent: "
            f"{type(raw_response).__name__}"
        )

    ingredients: list[dict] = []
    for item in getattr(orig, "ingredients", []) or []:
        name = str(getattr(item, "name", "") or "Unnamed ingredient").strip()
        qty = str(getattr(item, "quantity", "") or "").strip()
        notes = str(getattr(item, "notes", "") or "").strip()
        is_estimated = bool(getattr(item, "is_estimated", False))
        ingredients.append(
            {
                "name": name,
                "quantity": qty,
                "unit": "",
                "uncertain": is_estimated or _looks_like_andaaz(qty),
                "original_phrase": f"{qty} {name}".strip(),
                "note": notes,
            }
        )

    raw_steps = list(getattr(orig, "steps", []) or [])
    raw_steps.sort(key=lambda s: getattr(s, "step_number", 0))
    steps = [_format_cooking_step(s) for s in raw_steps]
    steps = [s for s in steps if s]

    total_minutes = sum(
        int(getattr(s, "duration_minutes", 0) or 0)
        for s in raw_steps
        if getattr(s, "duration_minutes", None)
    )
    cook_time = f"~{total_minutes} mins" if total_minutes > 0 else "Not specified"

    tips: list[str] = []
    chef_tip = str(getattr(my_touch, "chef_tip", "") or "").strip()
    if chef_tip:
        tips.append(chef_tip)

    unclear_steps = [
        str(item).strip()
        for item in (getattr(orig, "missing_or_unclear_details", []) or [])
        if str(item).strip()
    ]

    title = (
        str(getattr(orig, "title", "") or "").strip()
        or str(getattr(raw_response, "title", "") or "").strip()
        or "Untitled Recipe"
    )
    description = str(getattr(raw_response, "dish_summary", "") or "").strip()
    servings = str(getattr(orig, "servings", "") or "Not specified").strip()

    return {
        "title": title,
        "description": description,
        "servings": servings,
        "prep_time": "Not specified",
        "cook_time": cook_time,
        "ingredients": ingredients,
        "steps": steps,
        "tips": tips,
        "unclear_steps": unclear_steps,
        "source_notes": (
            "Extracted by Andaaz Se AI (Amazon Bedrock) preserving authentic "
            "spoken andaaz measurements."
        ),
        "layer": "original",
        "layer_label": "Layer 1 · Honest Original (As Filmed)",
    }


def _build_user_preferences(visual_notes: dict | None) -> Any:
    """Build `src.schemas.UserPreferences` safely from optional frontend visual_notes/prefs."""
    schemas_mod = importlib.import_module("src.schemas")
    UserPreferences = getattr(schemas_mod, "UserPreferences")

    vn = visual_notes if isinstance(visual_notes, dict) else {}
    pref_src = vn.get("preferences") or vn.get("my_touch_prefs") or vn
    if not isinstance(pref_src, dict):
        pref_src = {}

    allergies = pref_src.get("allergies") or []
    if isinstance(allergies, str):
        allergies = [a.strip() for a in allergies.split(",") if a.strip()]

    dietary_tags = pref_src.get("dietary_tags") or pref_src.get("diet") or []
    if isinstance(dietary_tags, str):
        dietary_tags = [d.strip() for d in dietary_tags.split(",") if d.strip()]

    spice_level = str(pref_src.get("spice_level") or "Medium").strip() or "Medium"

    raw_servings = pref_src.get("target_servings") or pref_src.get("servings") or 2
    try:
        target_servings = max(1, min(20, int(raw_servings)))
    except (TypeError, ValueError):
        target_servings = 2

    pantry_parts: list[str] = []
    if pref_src.get("pantry_notes"):
        pantry_parts.append(str(pref_src["pantry_notes"]).strip())
    if vn.get("text"):
        pantry_parts.append(str(vn["text"]).strip())
    elif vn.get("visual_notes_text"):
        pantry_parts.append(str(vn["visual_notes_text"]).strip())

    pantry_notes = "; ".join(p for p in pantry_parts if p) or None

    return UserPreferences(
        allergies=list(allergies),
        dietary_tags=list(dietary_tags),
        spice_level=spice_level,
        target_servings=target_servings,
        pantry_notes=pantry_notes,
    )


def _frontend_dict_to_recipe_response(recipe: dict) -> Any:
    """Convert the frontend recipe dict into a `src.schemas.RecipeResponse` for Q&A."""
    schemas_mod = importlib.import_module("src.schemas")
    IngredientItem = getattr(schemas_mod, "IngredientItem")
    CookingStep = getattr(schemas_mod, "CookingStep")
    OriginalRecipe = getattr(schemas_mod, "OriginalRecipe")
    AdaptedRecipe = getattr(schemas_mod, "AdaptedRecipe")
    RecipeResponse = getattr(schemas_mod, "RecipeResponse")

    title = str(recipe.get("title") or "Untitled Recipe").strip() or "Untitled Recipe"
    description = str(recipe.get("description") or f"Home-style {title}").strip()
    servings = str(recipe.get("servings") or "Not specified").strip()

    items = []
    for raw_ing in recipe.get("ingredients") or []:
        if isinstance(raw_ing, dict):
            name = str(raw_ing.get("name") or "Ingredient").strip() or "Ingredient"
            qty = str(raw_ing.get("quantity") or "").strip()
            unit = str(raw_ing.get("unit") or "").strip()
            combined_qty = f"{qty} {unit}".strip() or "as needed"
            note = str(raw_ing.get("note") or raw_ing.get("original_phrase") or "").strip() or None
            items.append(
                IngredientItem(
                    name=name,
                    quantity=combined_qty,
                    notes=note,
                    is_estimated=bool(raw_ing.get("uncertain", False)),
                )
            )
        else:
            text = str(raw_ing).strip()
            if text:
                items.append(IngredientItem(name=text, quantity="as needed", is_estimated=True))

    if not items:
        items = [IngredientItem(name="Recipe ingredients", quantity="as needed")]

    steps = []
    for idx, raw_step in enumerate(recipe.get("steps") or [], start=1):
        instruction = _format_cooking_step(raw_step)
        if instruction:
            steps.append(CookingStep(step_number=idx, instruction=instruction))
    if not steps:
        steps = [CookingStep(step_number=1, instruction="Follow the prepared cooking instructions.")]

    unclear = [
        str(u).strip() for u in (recipe.get("unclear_steps") or []) if str(u).strip()
    ]
    tips = [str(t).strip() for t in (recipe.get("tips") or []) if str(t).strip()]
    chef_tip = tips[0] if tips else "Taste and adjust seasoning before serving."

    orig = OriginalRecipe(
        title=title,
        servings=servings,
        ingredients=items,
        steps=steps,
        missing_or_unclear_details=unclear,
    )
    adapted = AdaptedRecipe(
        adapted_title=title,
        target_servings=servings,
        ingredients=items,
        steps=steps,
        changes_made=[],
        chef_tip=chef_tip,
    )
    return RecipeResponse(
        title=title,
        dish_summary=description,
        original_recipe=orig,
        my_touch_recipe=adapted,
    )


def _wrap_audio_pipeline_transcribe(fn_transcribe: Callable) -> Callable:
    """Adapt `audio_pipeline.transcribe_audio` to frontend's `transcribe_audio(file)` contract."""

    def _wrapped(file: Any) -> dict:
        audio_input = file
        if isinstance(file, (bytes, bytearray)):
            audio_input = _NamedAudioBytes(bytes(file))
        elif not getattr(file, "name", None):
            if hasattr(file, "getvalue"):
                audio_input = _NamedAudioBytes(file.getvalue())
            elif hasattr(file, "read"):
                data = file.read()
                if hasattr(file, "seek"):
                    file.seek(0)
                audio_input = _NamedAudioBytes(data)

        result = fn_transcribe(audio_input)
        if isinstance(result, dict) and not result.get("source_filename"):
            result = {**result, "source_filename": getattr(audio_input, "name", None)}
        return result

    return _wrapped


def _wrap_recipe_agent_generate(fn_generate: Callable) -> Callable:
    """Adapt `src.recipe_agent.generate_recipe` to frontend's `(transcript, visual_notes)` contract."""

    def _wrapped(transcript: str, visual_notes: dict | None = None) -> dict:
        enriched_transcript = (transcript or "").strip()
        if isinstance(visual_notes, dict):
            note_text = str(
                visual_notes.get("text") or visual_notes.get("visual_notes_text") or ""
            ).strip()
            if note_text:
                enriched_transcript = (
                    f"{enriched_transcript}\n\n"
                    f"Visual / utensil measurement notes from cook: {note_text}"
                )

        prefs = _build_user_preferences(visual_notes)
        raw_response = fn_generate(enriched_transcript, preferences=prefs)
        if isinstance(raw_response, dict):
            return raw_response
        return _recipe_response_to_frontend_dict(raw_response)

    return _wrapped


def _load_real_backend() -> tuple[Callable, Callable, Callable] | None:
    """Try importing teammates' real backend functions.

    Supports this repository's wired modules (`audio_pipeline`, `src.recipe_agent`,
    `storage` / `recipe_storage`) as well as generic `backend.*` layouts.
    """
    # Primary team layout in this repository
    try:
        m_audio = importlib.import_module("audio_pipeline")
        m_agent = importlib.import_module("src.recipe_agent")
        m_storage = importlib.import_module("storage")
        fn_transcribe = getattr(m_audio, "transcribe_audio")
        fn_generate = getattr(m_agent, "generate_recipe")
        fn_save = getattr(m_storage, "save_recipe")
        return (
            _wrap_audio_pipeline_transcribe(fn_transcribe),
            _wrap_recipe_agent_generate(fn_generate),
            fn_save,
        )
    except (ImportError, AttributeError):
        pass

    candidate_modules = [
        # Option A: single package `backend` exporting all three functions
        ("backend", "backend", "backend"),
        # Option B: separate teammate modules inside `backend/`
        ("backend.transcription", "backend.recipe_generator", "backend.storage"),
        ("backend.transcription", "backend.recipe_generator", "storage"),
        ("backend.transcription", "backend.recipe_generator", "recipe_storage"),
        # Option C: flat modules in project root
        ("transcription", "recipe_generator", "storage"),
        ("transcription", "recipe_generator", "recipe_storage"),
    ]

    for transcribe_mod, recipe_mod, storage_mod in candidate_modules:
        try:
            m_transcribe = importlib.import_module(transcribe_mod)
            m_recipe = importlib.import_module(recipe_mod)
            m_storage = importlib.import_module(storage_mod)
            return (
                getattr(m_transcribe, "transcribe_audio"),
                getattr(m_recipe, "generate_recipe"),
                getattr(m_storage, "save_recipe"),
            )
        except (ImportError, AttributeError):
            continue

    return None


def _load_real_storage_fn(fn_name: str) -> Callable | None:
    """Independently locate a storage function so S3/local storage works before AI modules are ready."""
    for mod_name in ("storage", "backend.storage", "recipe_storage", "backend"):
        try:
            mod = importlib.import_module(mod_name)
            fn = getattr(mod, fn_name, None)
            if callable(fn):
                return fn
        except ImportError:
            continue
    return None


def _load_real_transcribe_fn() -> Callable | None:
    """Independently locate transcribe_audio() if available."""
    try:
        mod = importlib.import_module("audio_pipeline")
        fn = getattr(mod, "transcribe_audio", None)
        if callable(fn):
            return _wrap_audio_pipeline_transcribe(fn)
    except ImportError:
        pass

    for mod_name in ("backend", "backend.transcription", "transcription"):
        try:
            mod = importlib.import_module(mod_name)
            fn = getattr(mod, "transcribe_audio", None)
            if callable(fn):
                return fn
        except ImportError:
            continue
    return None


def _load_real_generate_fn() -> Callable | None:
    """Independently locate generate_recipe() if available."""
    try:
        mod = importlib.import_module("src.recipe_agent")
        fn = getattr(mod, "generate_recipe", None)
        if callable(fn):
            return _wrap_recipe_agent_generate(fn)
    except ImportError:
        pass

    for mod_name in ("backend", "backend.recipe_generator", "recipe_generator"):
        try:
            mod = importlib.import_module(mod_name)
            fn = getattr(mod, "generate_recipe", None)
            if callable(fn):
                return fn
        except ImportError:
            continue
    return None


def real_backend_available() -> bool:
    """Return True if all three real backend modules are importable."""
    return _load_real_backend() is not None


def real_storage_available() -> bool:
    """Return True if the real storage module (`storage.py` or `recipe_storage.py`) is importable."""
    return _load_real_storage_fn("save_recipe") is not None


def _normalize_transcript(raw_result: Any) -> dict:
    """Normalize either a string or dict returned by transcribe_audio()."""
    if isinstance(raw_result, str):
        text = raw_result.strip()
        return {
            "text": text,
            "language": "Unknown",
            "confidence": None,
            "duration_seconds": None,
        }

    if isinstance(raw_result, dict):
        text = raw_result.get("text") or raw_result.get("transcript") or ""
        language = (
            raw_result.get("language")
            or raw_result.get("language_code")
            or "Unknown"
        )
        return {
            "text": str(text).strip(),
            "language": str(language),
            "confidence": raw_result.get("confidence"),
            "duration_seconds": raw_result.get("duration_seconds"),
            "source_filename": raw_result.get("source_filename"),
        }

    raise TypeError(
        "transcribe_audio() must return a dictionary or string, "
        f"got {type(raw_result).__name__}."
    )


def _normalize_recipe(raw_recipe: Any) -> dict:
    """Validate and normalize the dictionary (or RecipeResponse) returned by generate_recipe()."""
    if hasattr(raw_recipe, "original_recipe"):
        raw_recipe = _recipe_response_to_frontend_dict(raw_recipe)

    if not isinstance(raw_recipe, dict):
        raise TypeError(
            "generate_recipe() must return a dictionary, "
            f"got {type(raw_recipe).__name__}."
        )

    ingredients = []
    for item in raw_recipe.get("ingredients") or []:
        if isinstance(item, dict):
            ingredients.append(
                {
                    "name": str(item.get("name", "Unnamed ingredient")),
                    "quantity": str(item.get("quantity", "")),
                    "unit": str(item.get("unit", "")),
                    "uncertain": bool(item.get("uncertain", False)),
                    "original_phrase": str(item.get("original_phrase", "")),
                    "note": str(item.get("note", "")),
                }
            )
        else:
            ingredients.append(
                {
                    "name": str(item),
                    "quantity": "",
                    "unit": "",
                    "uncertain": True,
                    "original_phrase": str(item),
                    "note": "Quantity not structured by backend.",
                }
            )

    steps = [
        _format_cooking_step(step)
        for step in (raw_recipe.get("steps") or [])
        if _format_cooking_step(step)
    ]
    tips = [str(tip) for tip in (raw_recipe.get("tips") or []) if str(tip).strip()]
    unclear_steps = [
        str(note).strip()
        for note in (raw_recipe.get("unclear_steps") or [])
        if str(note).strip()
    ]

    return {
        "title": str(raw_recipe.get("title") or "Untitled Recipe"),
        "description": str(raw_recipe.get("description") or ""),
        "servings": str(raw_recipe.get("servings") or "Not specified"),
        "prep_time": str(raw_recipe.get("prep_time") or "Not specified"),
        "cook_time": str(raw_recipe.get("cook_time") or "Not specified"),
        "ingredients": ingredients,
        "steps": steps,
        "tips": tips,
        "unclear_steps": unclear_steps,
        "source_notes": str(raw_recipe.get("source_notes") or ""),
        "layer": str(raw_recipe.get("layer") or "original"),
        "layer_label": str(
            raw_recipe.get("layer_label") or "Layer 1 · Honest Original (As Filmed)"
        ),
    }


def _normalize_save_ref(raw_ref: Any) -> dict:
    """Normalize either a string reference ID or dict returned by save_recipe()."""
    if isinstance(raw_ref, str):
        return {
            "reference_id": raw_ref,
            "message": f"Saved recipe reference: {raw_ref}",
        }
    if isinstance(raw_ref, dict):
        ref_id = (
            raw_ref.get("reference_id")
            or raw_ref.get("s3_key")
            or raw_ref.get("id")
            or raw_ref.get("recipe_id")
            or "saved"
        )
        return {
            **raw_ref,
            "reference_id": str(ref_id),
            "message": str(
                raw_ref.get("message") or f"Saved recipe reference: {ref_id}"
            ),
        }
    return {
        "reference_id": str(raw_ref),
        "message": f"Saved recipe reference: {raw_ref}",
    }


def transcribe_audio(file: Any, use_mock: bool = DEFAULT_USE_MOCK) -> dict:
    """Call the active backend's transcribe_audio(file) and normalize the result."""
    if file is None:
        raise ValueError("No audio file provided.")

    if not use_mock:
        real_fns = _load_real_backend()
        fn_transcribe = real_fns[0] if real_fns is not None else _load_real_transcribe_fn()
        if fn_transcribe is None:
            raise RuntimeError(
                "Real backend transcription module was not found. Keep Mock Mode "
                "enabled or wire your teammates' modules in backend_adapter.py."
            )
        raw = fn_transcribe(file)
    else:
        raw = mock_backend.transcribe_audio(file)

    normalized = _normalize_transcript(raw)
    if not normalized["text"]:
        raise ValueError(
            "Transcription returned empty text. Please try a clearer recording."
        )
    return normalized


def generate_recipe(
    transcript: str,
    visual_notes: dict | None = None,
    use_mock: bool = DEFAULT_USE_MOCK,
) -> dict:
    """Call the active backend's generate_recipe(transcript, visual_notes)."""
    if not transcript or not transcript.strip():
        raise ValueError("Transcript cannot be empty when generating a recipe.")

    if not use_mock:
        real_fns = _load_real_backend()
        fn_generate = real_fns[1] if real_fns is not None else _load_real_generate_fn()
        if fn_generate is None:
            raise RuntimeError(
                "Real backend recipe generator module was not found. Keep Mock Mode "
                "enabled or wire your teammates' modules in backend_adapter.py."
            )
        raw = fn_generate(transcript, visual_notes or {})
    else:
        raw = mock_backend.generate_recipe(transcript, visual_notes or {})

    return _normalize_recipe(raw)


def save_recipe(
    recipe: dict,
    source_info: dict | None = None,
    use_mock: bool = DEFAULT_USE_MOCK,
) -> dict:
    """Call the active backend's save_recipe(recipe, source_info).

    Uses real S3/local storage when `use_mock=False` OR when `ANDAAZ_LIVE_STORAGE=true`,
    so live S3 persistence works immediately without waiting for AI modules.
    """
    if not recipe:
        raise ValueError("No recipe to save.")

    if not use_mock or _use_real_storage():
        fn_save = _load_real_storage_fn("save_recipe")
        if fn_save is None:
            raise RuntimeError(
                "Real storage module was not found. Ensure storage.py or "
                "recipe_storage.py is at the repo root, or keep Mock Mode enabled."
            )
        raw = fn_save(recipe, source_info or {})
    else:
        raw = mock_backend.save_recipe(recipe, source_info or {})

    return _normalize_save_ref(raw)


def _load_optional_backend_fn(name: str) -> Callable | None:
    """Optionally locate an extended backend hook without breaking the 3 core contracts."""
    for mod_name in ("backend", "backend.recipe_generator", "recipe_generator"):
        try:
            mod = importlib.import_module(mod_name)
            fn = getattr(mod, name, None)
            if callable(fn):
                return fn
        except ImportError:
            continue
    return None


def adapt_recipe(
    base_recipe: dict,
    preferences: dict | None = None,
    use_mock: bool = DEFAULT_USE_MOCK,
) -> tuple[dict, list[dict]]:
    """Build Layer 2 ('My Touch') adapted recipe + explicit changelog.

    Uses a teammate's optional `adapt_recipe(base_recipe, preferences)` hook if
    available in live mode; otherwise falls back cleanly to local deterministic rules.
    """
    if not use_mock:
        fn_adapt = _load_optional_backend_fn("adapt_recipe")
        if fn_adapt is not None:
            raw = fn_adapt(base_recipe, preferences or {})
            if isinstance(raw, tuple) and len(raw) == 2:
                return raw[0], list(raw[1] or [])
            if isinstance(raw, dict):
                return raw, list(raw.get("layer_changes") or [])
    return recipe_utils.adapt_recipe_my_touch(base_recipe, preferences or {})


def ask_cooking_assistant(
    question: str,
    recipe: dict,
    preferences: dict | None = None,
    use_mock: bool = DEFAULT_USE_MOCK,
) -> tuple[str, bool]:
    """Answer a mid-cook 'What if?' question.

    Returns `(answer_text, used_live_backend)`.
    Uses `src.recipe_agent.ask_cooking_assistant` in live mode and falls back cleanly
    to the local recipe-aware helper if no live hook exists.
    """
    if not use_mock:
        fn_ask = _load_optional_backend_fn("ask_cooking_assistant")
        if fn_ask is not None:
            return str(fn_ask(question, recipe, preferences or {})), True

        try:
            agent_mod = importlib.import_module("src.recipe_agent")
            fn_agent_ask = getattr(agent_mod, "ask_cooking_assistant", None)
            if callable(fn_agent_ask):
                recipe_ctx = _frontend_dict_to_recipe_response(recipe or {})
                layer = (
                    "original"
                    if str((recipe or {}).get("layer", "")).strip().lower() == "original"
                    else "my_touch"
                )
                prompt_q = (question or "").strip()
                if preferences:
                    prompt_q = f"{prompt_q}\n(User kitchen preferences: {preferences})"
                return str(fn_agent_ask(prompt_q, recipe_ctx, active_layer=layer)), True
        except ImportError:
            pass

    return mock_backend.ask_cooking_assistant(question, recipe, preferences), False


# ---------------------------------------------------------------------------
# Optional Storage Helpers (safe pass-throughs for saved library & validation)
# ---------------------------------------------------------------------------


def validate_recipe(
    recipe: dict,
    visual_notes: list[dict] | dict | None = None,
) -> list[dict]:
    """Run real recipe_storage.validate_recipe() if available, else return []."""
    fn_validate = _load_real_storage_fn("validate_recipe")
    if fn_validate is None:
        return []
    return list(fn_validate(recipe, visual_notes) or [])


def list_saved_recipes() -> list[dict]:
    """List saved recipes from real S3/local storage if available, else return []."""
    fn_list = _load_real_storage_fn("list_recipes")
    if fn_list is None:
        return []
    return list(fn_list() or [])


def load_saved_recipe(s3_key: str) -> dict | None:
    """Load a full saved recipe payload from real S3/local storage."""
    fn_load = _load_real_storage_fn("load_recipe")
    if fn_load is None:
        return None
    return fn_load(s3_key)


def get_storage_status() -> dict:
    """Return active storage mode/bucket info for UI diagnostics."""
    fn_status = _load_real_storage_fn("get_storage_status")
    if fn_status is None:
        return {"mode": "mock", "use_local_storage": True, "bucket": None}
    return dict(fn_status())