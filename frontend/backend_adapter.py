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
import sys
from typing import Any, Callable

# Ensure repo root modules (storage.py, recipe_storage.py, visual_evidence.py)
# are importable even when Streamlit is launched from inside the frontend subfolder.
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


def _use_real_storage() -> bool:
    """Evaluate ANDAAZ_LIVE_STORAGE dynamically while respecting module-level override."""
    env_val = os.getenv("ANDAAZ_LIVE_STORAGE")
    if env_val is not None:
        return env_val.strip().lower() == "true"
    return USE_REAL_STORAGE


def _load_real_backend() -> tuple[Callable, Callable, Callable] | None:
    """Try importing teammates' real backend functions.

    Expected teammate module paths (customize these once your team finalizes names):
    - `backend.transcribe.transcribe_audio` (or `services.transcribe_audio`)
    - `backend.recipe.generate_recipe` (or `services.generate_recipe`)
    - `backend.storage.save_recipe` / `storage.save_recipe` / `recipe_storage.save_recipe`

    Returns None if all three real modules are not present yet.
    """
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
        return {
            "text": str(text).strip(),
            "language": raw_result.get("language", "Unknown"),
            "confidence": raw_result.get("confidence"),
            "duration_seconds": raw_result.get("duration_seconds"),
            "source_filename": raw_result.get("source_filename"),
        }

    raise TypeError(
        "transcribe_audio() must return a dictionary or string, "
        f"got {type(raw_result).__name__}."
    )


def _normalize_recipe(raw_recipe: Any) -> dict:
    """Validate and normalize the dictionary returned by generate_recipe()."""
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
        str(step) for step in (raw_recipe.get("steps") or []) if str(step).strip()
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
    Falls back cleanly to the local recipe-aware helper if no live hook exists yet.
    """
    if not use_mock:
        fn_ask = _load_optional_backend_fn("ask_cooking_assistant")
        if fn_ask is not None:
            return str(fn_ask(question, recipe, preferences or {})), True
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
