"""Root storage bridge connecting frontend backend_adapter.py to recipe_storage & visual_evidence."""

from __future__ import annotations

from typing import Any

from dotenv import load_dotenv

load_dotenv()

from recipe_storage import (
    build_save_response,
    delete_recipe,
    get_storage_status,
    list_recipes,
    load_recipe,
    save_recipe as _save_recipe_core,
    search_recipes,
    update_recipe,
    validate_recipe,
)
from visual_evidence import load_visual_evidence, store_visual_evidence


def _extract_image_bytes(img: Any) -> tuple[bytes, str] | None:
    """Extract (bytes, filename) from Streamlit UploadedFile, file-like object, or raw bytes."""
    if isinstance(img, (bytes, bytearray)):
        return bytes(img), "reference_photo.jpg"
    if hasattr(img, "getvalue"):
        data = img.getvalue()
        if data:
            return bytes(data), getattr(img, "name", "reference_photo.jpg")
        return None
    if hasattr(img, "read"):
        data = img.read()
        if hasattr(img, "seek"):
            img.seek(0)
        if data:
            return bytes(data), getattr(img, "name", "reference_photo.jpg")
        return None
    return None


def _collect_uploaded_images(source_info: dict[str, Any]) -> list[Any]:
    """Gather uploaded photo objects from any key the frontend may populate."""
    images: list[Any] = []
    for key in ("images", "reference_photos", "photos"):
        val = source_info.get(key)
        if isinstance(val, list):
            images.extend(val)

    visual_notes = source_info.get("visual_notes")
    if isinstance(visual_notes, dict) and isinstance(visual_notes.get("images"), list):
        images.extend(visual_notes["images"])

    return images


def save_recipe(
    recipe: dict[str, Any],
    source_info: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Save recipe + any uploaded visual evidence photos to S3 or local storage.

    Returns the normalized dictionary expected by frontend `backend_adapter.py`.
    """
    if not isinstance(recipe, dict) or not recipe.get("title"):
        raise ValueError("Cannot save an empty recipe without a title.")

    raw_source = dict(source_info or {})
    visual_refs: list[dict[str, Any]] = list(raw_source.get("visual_evidence") or [])

    note_text = ""
    if isinstance(raw_source.get("visual_notes"), dict):
        note_text = str(raw_source["visual_notes"].get("text") or "").strip()

    for idx, img in enumerate(_collect_uploaded_images(raw_source), start=1):
        extracted = _extract_image_bytes(img)
        if extracted:
            img_bytes, img_name = extracted
            note = note_text or img_name
            ref = store_visual_evidence(img_bytes, note, f"reference_{idx}")
            visual_refs.append(ref)

    clean_source = dict(raw_source)
    for key in ("images", "reference_photos", "photos"):
        clean_source.pop(key, None)

    if isinstance(clean_source.get("visual_notes"), dict):
        vn_copy = dict(clean_source["visual_notes"])
        vn_copy.pop("images", None)
        clean_source["visual_notes"] = vn_copy

    clean_source["visual_evidence"] = visual_refs

    s3_key = _save_recipe_core(recipe, clean_source)
    issues = validate_recipe(recipe, visual_refs)
    return build_save_response(
        s3_key=s3_key,
        recipe=recipe,
        visual_evidence=visual_refs,
        validation=issues,
    )


__all__ = [
    "save_recipe",
    "load_recipe",
    "update_recipe",
    "delete_recipe",
    "list_recipes",
    "search_recipes",
    "validate_recipe",
    "get_storage_status",
    "store_visual_evidence",
    "load_visual_evidence",
]