"""Integration wiring for Andaaz Se backend contracts.

This file is the ONLY bridge between your Streamlit UI and your teammates'
backend modules. When teammates finish their AWS/agent modules:
1. Update the imports inside `_load_real_backend()` below.
2. Set `USE_MOCK_BACKEND=false` (or switch the sidebar toggle in the UI).

Do not copy or rewrite teammates' AWS/agent logic into the frontend.
"""

from __future__ import annotations

import importlib
import os
from typing import Any, Callable

import mock_backend
import recipe_utils


# Set environment variable ANDAAZ_USE_MOCK=false when teammates' modules are ready.
DEFAULT_USE_MOCK = os.getenv("ANDAAZ_USE_MOCK", "true").strip().lower() != "false"


def _load_real_backend() -> tuple[Callable, Callable, Callable] | None:
    """Try importing teammates' real backend functions.

    Expected teammate module paths (customize these once your team finalizes names):
    - `backend.transcribe.transcribe_audio` (or `services.transcribe_audio`)
    - `backend.recipe.generate_recipe` (or `services.generate_recipe`)
    - `backend.storage.save_recipe` (or `services.save_recipe`)

    Returns None if the real modules are not present yet.
    """
    candidate_modules = [
        # Option A: single package `backend` exporting all three functions
        ("backend", "backend", "backend"),
        # Option B: separate teammate modules inside `backend/`
        ("backend.transcription", "backend.recipe_generator", "backend.storage"),
        # Option C: flat modules in project root
        ("transcription", "recipe_generator", "storage"),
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


def real_backend_available() -> bool:
    """Return True if teammates' real backend modules are importable."""
    return _load_real_backend() is not None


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
        text = (
            raw_result.get("text")
            or raw_result.get("transcript")
            or ""
        )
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

    steps = [str(step) for step in (raw_recipe.get("steps") or []) if str(step).strip()]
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
        "layer_label": str(raw_recipe.get("layer_label") or "Layer 1 · Honest Original (As Filmed)"),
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
            or raw_ref.get("id")
            or raw_ref.get("recipe_id")
            or "saved"
        )
        return {
            **raw_ref,
            "reference_id": str(ref_id),
            "message": str(raw_ref.get("message") or f"Saved recipe reference: {ref_id}"),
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
        if real_fns is None:
            raise RuntimeError(
                "Real backend modules were not found. Keep Mock Mode enabled or "
                "wire your teammates' modules in backend_adapter.py."
            )
        fn_transcribe, _, _ = real_fns
        raw = fn_transcribe(file)
    else:
        raw = mock_backend.transcribe_audio(file)

    normalized = _normalize_transcript(raw)
    if not normalized["text"]:
        raise ValueError("Transcription returned empty text. Please try a clearer recording.")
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
        if real_fns is None:
            raise RuntimeError(
                "Real backend modules were not found. Keep Mock Mode enabled or "
                "wire your teammates' modules in backend_adapter.py."
            )
        _, fn_generate, _ = real_fns
        raw = fn_generate(transcript, visual_notes or {})
    else:
        raw = mock_backend.generate_recipe(transcript, visual_notes or {})

    return _normalize_recipe(raw)


def save_recipe(
    recipe: dict,
    source_info: dict | None = None,
    use_mock: bool = DEFAULT_USE_MOCK,
) -> dict:
    """Call the active backend's save_recipe(recipe, source_info)."""
    if not recipe:
        raise ValueError("No recipe to save.")

    if not use_mock:
        real_fns = _load_real_backend()
        if real_fns is None:
            raise RuntimeError(
                "Real backend modules were not found. Keep Mock Mode enabled or "
                "wire your teammates' modules in backend_adapter.py."
            )
        _, _, fn_save = real_fns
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
