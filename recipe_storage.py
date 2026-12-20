"""Recipe persistence, validation, and S3/local storage backend for AndaazSe.

Backward-compatible with all existing tests and STORAGE_API.md contracts while
supporting the Streamlit frontend's structured two-layer recipe schema,
AWS CLI `aws login` profiles, and optional custom S3 endpoints.
"""

from __future__ import annotations

import copy
import json
import os
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import boto3
from botocore.exceptions import (
    BotoCoreError,
    ClientError,
    NoCredentialsError,
    PartialCredentialsError,
)
from dotenv import load_dotenv

load_dotenv()

# ---------------------------------------------------------------------------
# Constants & Configuration
# ---------------------------------------------------------------------------

LOCAL_STORAGE_DIR = Path(".local_storage")
RECIPES_PREFIX = "recipes"

UNCERTAIN_TERMS: tuple[str, ...] = (
    # Hindi / Hinglish andaaz phrases
    "thoda",
    "thoda sa",
    "thodi",
    "thodi si",
    "andaaz",
    "andaz",
    "andaaz se",
    "andaz se",
    "andaza",
    "swaad",
    "swad",
    "swaad anusaar",
    "swad anusar",
    "chutki",
    "chutki bhar",
    "mutthi",
    "mutthi bhar",
    "katori",
    "chamach",
    "chammach",
    "zaroorat",
    "hisab se",
    # English vague cooking phrases
    "pinch",
    "handful",
    "to taste",
    "as needed",
    "as required",
    "approx",
    "approximately",
    "around",
    "about",
    "maybe",
    "generous",
    "splash",
    "dash",
    "drizzle",
    "little",
    "some",
    "few",
    "several",
    "eye-ball",
    "eyeball",
    "roughly",
)

_UNCERTAIN_PATTERN = re.compile(
    r"\b(?:"
    + "|".join(re.escape(term) for term in sorted(UNCERTAIN_TERMS, key=len, reverse=True))
    + r")\b",
    flags=re.IGNORECASE,
)


# ---------------------------------------------------------------------------
# Internal Environment & Client Helpers (evaluated dynamically for pytest)
# ---------------------------------------------------------------------------


def _use_local_storage() -> bool:
    return os.getenv("USE_LOCAL_STORAGE", "true").strip().lower() == "true"


def _get_bucket_name() -> str:
    bucket = os.getenv("S3_BUCKET_NAME", "").strip()
    if not bucket:
        raise ValueError(
            "S3_BUCKET_NAME is not set in environment or .env. "
            "Set S3_BUCKET_NAME (e.g. andaaz--se) or enable USE_LOCAL_STORAGE=true."
        )
    return bucket


def _get_aws_region() -> str:
    return os.getenv("AWS_REGION", "ap-south-1").strip() or "ap-south-1"


def _get_aws_profile() -> str | None:
    profile = os.getenv("AWS_PROFILE", "").strip()
    return profile or None


def _get_endpoint_url() -> str | None:
    endpoint = os.getenv("S3_ENDPOINT_URL", "").strip()
    return endpoint or None


def _get_local_recipes_dir() -> Path:
    env_dir = os.getenv("LOCAL_STORAGE_DIR", "").strip()
    base_dir = Path(env_dir) if env_dir else LOCAL_STORAGE_DIR
    recipes_dir = base_dir / RECIPES_PREFIX
    recipes_dir.mkdir(parents=True, exist_ok=True)
    return recipes_dir


def _get_s3_client():
    """Create a boto3 S3 client honoring AWS_PROFILE (aws login), AWS_REGION, and optional S3_ENDPOINT_URL."""
    profile = _get_aws_profile()
    region = _get_aws_region()
    endpoint_url = _get_endpoint_url()

    session_kwargs: dict[str, Any] = {"region_name": region}
    if profile:
        session_kwargs["profile_name"] = profile

    session = boto3.Session(**session_kwargs)
    client_kwargs: dict[str, Any] = {"region_name": region}
    if endpoint_url:
        client_kwargs["endpoint_url"] = endpoint_url

    return session.client("s3", **client_kwargs)


def _handle_s3_error(exc: Exception, operation: str) -> None:
    """Translate raw AWS credential/session/service errors into actionable messages."""
    profile = _get_aws_profile() or "andaazse-live"
    region = _get_aws_region()

    if isinstance(exc, (NoCredentialsError, PartialCredentialsError)):
        raise RuntimeError(
            f"AWS credentials missing during {operation}. "
            f"Run `aws login --profile {profile} --region {region}` or set USE_LOCAL_STORAGE=true."
        ) from exc

    if isinstance(exc, ClientError):
        code = exc.response.get("Error", {}).get("Code", "")
        msg = exc.response.get("Error", {}).get("Message", str(exc))

        if code in {"NoSuchKey", "404", "NotFound"}:
            raise FileNotFoundError(
                f"Recipe not found in S3 during {operation}: {msg}"
            ) from exc
        if code in {"ExpiredToken", "ExpiredTokenException", "RequestExpired"}:
            raise RuntimeError(
                f"AWS login session expired during {operation}. "
                f"Refresh it by running: aws login --profile {profile} --region {region}"
            ) from exc
        if code == "NotSignedUp":
            raise RuntimeError(
                f"AWS account S3 service is not activated yet (NotSignedUp) during {operation}."
            ) from exc
        if code in {"AccessDenied", "AllAccessDisabled"}:
            raise PermissionError(
                f"Access denied to S3 bucket '{os.getenv('S3_BUCKET_NAME', '')}' during {operation}: {msg}"
            ) from exc
        raise RuntimeError(f"AWS S3 error ({code}) during {operation}: {msg}") from exc

    if isinstance(exc, BotoCoreError):
        text = str(exc)
        if "token" in text.lower() or "sso" in text.lower() or "login" in text.lower():
            raise RuntimeError(
                f"AWS login session needs refresh during {operation}. "
                f"Run: aws login --profile {profile} --region {region}"
            ) from exc
        raise RuntimeError(f"AWS client error during {operation}: {text}") from exc

    raise exc


# ---------------------------------------------------------------------------
# Key, JSON & Payload Normalization Helpers
# ---------------------------------------------------------------------------


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _normalize_s3_key(s3_key: str) -> str:
    """Normalize recipe key or bare ID into 'recipes/<id>.json' while blocking traversal."""
    if not s3_key or not isinstance(s3_key, str):
        raise ValueError("s3_key must be a non-empty string.")

    cleaned = s3_key.strip().replace("\\", "/").lstrip("/")
    if ".." in cleaned.split("/"):
        raise ValueError(f"Invalid recipe key (path traversal blocked): {s3_key}")

    if not cleaned.startswith(f"{RECIPES_PREFIX}/"):
        cleaned = f"{RECIPES_PREFIX}/{cleaned}"
    if not cleaned.endswith(".json"):
        cleaned = f"{cleaned}.json"
    return cleaned


def _extract_recipe_id(s3_key: str) -> str:
    return Path(_normalize_s3_key(s3_key)).stem


def _local_path_for_key(s3_key: str) -> Path:
    normalized = _normalize_s3_key(s3_key)
    filename = Path(normalized).name
    return _get_local_recipes_dir() / filename


def _sanitize_for_json(value: Any) -> Any:
    """Convert arbitrary nested objects (e.g., Streamlit UploadedFile, Path) into JSON-safe values."""
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, Path):
        return str(value)
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, (bytes, bytearray)):
        return f"<bytes:{len(value)}>"
    if isinstance(value, dict):
        return {str(k): _sanitize_for_json(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [_sanitize_for_json(v) for v in value]
    return getattr(value, "name", str(value))


def _deduplicate_visual_evidence(items: list[Any]) -> list[Any]:
    """Deduplicate visual evidence metadata entries while preserving insertion order."""
    seen: set[str] = set()
    unique: list[Any] = []
    for item in items:
        if isinstance(item, dict):
            dedup_key = (
                item.get("photo_s3_key")
                or item.get("s3_key")
                or item.get("evidence_id")
                or json.dumps(item, sort_keys=True, default=str)
            )
        else:
            dedup_key = str(item)

        if dedup_key not in seen:
            seen.add(dedup_key)
            unique.append(item)
    return unique


def _prepare_source_info(source_info: dict | None) -> dict[str, Any]:
    """Sanitize source_info and deduplicate any attached visual_evidence list."""
    if not source_info:
        return {}
    sanitized = _sanitize_for_json(source_info)
    if not isinstance(sanitized, dict):
        return {"raw_source": sanitized}
    if isinstance(sanitized.get("visual_evidence"), list):
        sanitized["visual_evidence"] = _deduplicate_visual_evidence(
            sanitized["visual_evidence"]
        )
    return sanitized


def _key_exists(s3_key: str) -> bool:
    """Check whether a recipe key already exists (used to prevent ID collisions)."""
    normalized = _normalize_s3_key(s3_key)
    if _use_local_storage():
        return _local_path_for_key(normalized).exists()

    try:
        s3 = _get_s3_client()
        s3.head_object(Bucket=_get_bucket_name(), Key=normalized)
        return True
    except ClientError as exc:
        code = exc.response.get("Error", {}).get("Code", "")
        if code in {"404", "NoSuchKey", "NotFound"}:
            return False
        _handle_s3_error(exc, "checking recipe key existence")
    except Exception as exc:
        _handle_s3_error(exc, "checking recipe key existence")
    return False


def _generate_unique_recipe_id() -> tuple[str, str]:
    """Generate a collision-free 8-character hex recipe ID and matching S3 key."""
    for _ in range(10):
        recipe_id = uuid.uuid4().hex[:8]
        s3_key = f"{RECIPES_PREFIX}/{recipe_id}.json"
        if not _key_exists(s3_key):
            return recipe_id, s3_key
    recipe_id = uuid.uuid4().hex[:12]
    return recipe_id, f"{RECIPES_PREFIX}/{recipe_id}.json"


def _write_payload(s3_key: str, payload: dict[str, Any]) -> None:
    """Persist serialized JSON payload to local storage or S3."""
    normalized = _normalize_s3_key(s3_key)
    body = json.dumps(payload, indent=2, ensure_ascii=False)

    if _use_local_storage():
        target = _local_path_for_key(normalized)
        target.write_text(body, encoding="utf-8")
        return

    try:
        s3 = _get_s3_client()
        s3.put_object(
            Bucket=_get_bucket_name(),
            Key=normalized,
            Body=body.encode("utf-8"),
            ContentType="application/json; charset=utf-8",
        )
    except Exception as exc:
        _handle_s3_error(exc, f"writing {normalized}")


def _read_payload(s3_key: str) -> dict[str, Any]:
    """Read and parse a stored JSON payload from local storage or S3."""
    normalized = _normalize_s3_key(s3_key)

    if _use_local_storage():
        target = _local_path_for_key(normalized)
        if not target.exists():
            raise FileNotFoundError(f"Recipe not found in local storage: {normalized}")
        return json.loads(target.read_text(encoding="utf-8"))

    try:
        s3 = _get_s3_client()
        response = s3.get_object(Bucket=_get_bucket_name(), Key=normalized)
        raw_bytes = response["Body"].read()
        return json.loads(raw_bytes.decode("utf-8"))
    except Exception as exc:
        _handle_s3_error(exc, f"reading {normalized}")
        raise


def _has_uncertain_term(text: str) -> bool:
    return bool(text and _UNCERTAIN_PATTERN.search(text))


# ---------------------------------------------------------------------------
# Public Validation API
# ---------------------------------------------------------------------------


def validate_recipe(
    recipe: dict[str, Any],
    visual_notes: list[dict[str, Any]] | dict[str, Any] | None = None,
) -> list[dict[str, str]]:
    """Validate recipe completeness, uncertain quantities, and visual evidence links.

    Supports both legacy plain-string ingredients (e.g. ``"Milk - thoda sa"``) and
    the Streamlit frontend's structured ingredient dicts (``name``, ``quantity``,
    ``unit``, ``uncertain``, ``original_phrase``, ``note``).

    Returns a list of issue dicts with keys:
        - ``field``: section name (``"title"``, ``"ingredients"``, ``"steps"``, etc.)
        - ``severity``: ``"error"`` | ``"warning"`` | ``"info"``
        - ``message``: human-readable guidance for UI display
    """
    issues: list[dict[str, str]] = []

    if not isinstance(recipe, dict):
        return [
            {
                "field": "recipe",
                "severity": "error",
                "message": "Recipe payload must be a dictionary.",
            }
        ]

    # 1. Required structural fields -> "error"
    title = str(recipe.get("title") or "").strip()
    if not title:
        issues.append(
            {
                "field": "title",
                "severity": "error",
                "message": "Recipe is missing a title.",
            }
        )

    ingredients = recipe.get("ingredients")
    if not isinstance(ingredients, list) or len(ingredients) == 0:
        issues.append(
            {
                "field": "ingredients",
                "severity": "error",
                "message": "Recipe must include at least one ingredient.",
            }
        )
    else:
        for idx, item in enumerate(ingredients, start=1):
            if isinstance(item, dict):
                name = str(item.get("name") or "").strip()
                qty = str(item.get("quantity") or "").strip()
                unit = str(item.get("unit") or "").strip()
                phrase = str(item.get("original_phrase") or "").strip()
                note = str(item.get("note") or "").strip()
                explicit_uncertain = bool(item.get("uncertain", False))

                if not name:
                    issues.append(
                        {
                            "field": "ingredients",
                            "severity": "warning",
                            "message": f"Ingredient #{idx} is missing a name.",
                        }
                    )
                    continue

                qty_unit = f"{qty} {unit}".strip()
                detail = phrase or qty_unit
                label = f"{name} - {detail}" if detail else name
                search_blob = " ".join(
                    part for part in (name, qty, unit, phrase) if part
                )

                if explicit_uncertain or _has_uncertain_term(search_blob):
                    msg = f"Uncertain quantity needs user review: {label}"
                    if note and note.lower() not in msg.lower():
                        msg = f"{msg} ({note})"
                    issues.append(
                        {
                            "field": "ingredients",
                            "severity": "warning",
                            "message": msg,
                        }
                    )
            else:
                text = str(item or "").strip()
                if not text:
                    issues.append(
                        {
                            "field": "ingredients",
                            "severity": "warning",
                            "message": f"Ingredient #{idx} is blank.",
                        }
                    )
                    continue

                if _has_uncertain_term(text):
                    issues.append(
                        {
                            "field": "ingredients",
                            "severity": "warning",
                            "message": f"Uncertain quantity needs user review: {text}",
                        }
                    )

    steps = recipe.get("steps")
    if not isinstance(steps, list) or not any(str(s or "").strip() for s in steps):
        issues.append(
            {
                "field": "steps",
                "severity": "error",
                "message": "Recipe must include at least one cooking step.",
            }
        )

    # 2. Optional Layer 1 unclear_steps from frontend -> "info"
    unclear_steps = recipe.get("unclear_steps")
    if isinstance(unclear_steps, list):
        for note in unclear_steps:
            text = str(note or "").strip()
            if text:
                issues.append(
                    {
                        "field": "unclear_steps",
                        "severity": "info",
                        "message": f"Unclear step needs confirmation: {text}",
                    }
                )

    # 3. Optional visual evidence placement check -> "info"
    evidence_items: list[Any] = []
    if isinstance(visual_notes, list):
        evidence_items = visual_notes
    elif isinstance(visual_notes, dict):
        if isinstance(visual_notes.get("visual_evidence"), list):
            evidence_items = visual_notes["visual_evidence"]

    for idx, ev in enumerate(evidence_items, start=1):
        if not isinstance(ev, dict):
            continue
        stage_id = str(ev.get("stage_id") or "").strip().lower()
        status = str(ev.get("status") or "").strip().lower()
        if not stage_id or stage_id == "unplaced" or status == "unplaced":
            ev_label = (
                str(ev.get("note") or "").strip()
                or str(ev.get("photo_s3_key") or "").strip()
                or f"photo #{idx}"
            )
            issues.append(
                {
                    "field": "visual_evidence",
                    "severity": "info",
                    "message": f"Visual evidence is unplaced (no cooking stage linked): {ev_label}",
                }
            )

    return issues


# ---------------------------------------------------------------------------
# Public CRUD Storage API
# ---------------------------------------------------------------------------


def save_recipe(
    recipe: dict[str, Any], source_info: dict[str, Any] | None = None
) -> str:
    """Save a recipe dictionary and optional source metadata to local storage or S3.

    Preserves all standard and Layer 1 / Layer 2 fields (title, description,
    servings, prep_time, cook_time, ingredients, steps, tips, unclear_steps,
    source_notes, layer, layer_label, etc.).

    Returns:
        Storage key string, e.g. ``"recipes/a78e8e63.json"``.
    """
    if not isinstance(recipe, dict) or not recipe:
        raise ValueError("Cannot save an empty or invalid recipe dictionary.")

    recipe_copy = _sanitize_for_json(copy.deepcopy(recipe))
    clean_source = _prepare_source_info(source_info)
    visual_notes = (
        clean_source.get("visual_evidence")
        if isinstance(clean_source.get("visual_evidence"), list)
        else None
    )

    recipe_id, s3_key = _generate_unique_recipe_id()
    now_iso = _utc_now_iso()

    payload: dict[str, Any] = {
        "recipe_id": recipe_id,
        "s3_key": s3_key,
        "saved_at": now_iso,
        "updated_at": now_iso,
        "source_info": clean_source,
        "recipe": recipe_copy,
        "validation": validate_recipe(recipe_copy, visual_notes),
    }

    _write_payload(s3_key, payload)
    return s3_key


def load_recipe(s3_key: str) -> dict[str, Any]:
    """Load the full stored recipe payload by S3 key or recipe ID."""
    return _read_payload(s3_key)


def update_recipe(
    s3_key: str,
    recipe: dict[str, Any],
    source_info: dict[str, Any] | None = None,
) -> str:
    """Update an existing recipe in place while preserving its ID and original saved_at timestamp."""
    if not isinstance(recipe, dict) or not recipe:
        raise ValueError("Cannot update with an empty or invalid recipe dictionary.")

    normalized = _normalize_s3_key(s3_key)
    existing = _read_payload(normalized)

    recipe_copy = _sanitize_for_json(copy.deepcopy(recipe))
    merged_source = copy.deepcopy(existing.get("source_info") or {})

    if source_info is not None:
        incoming = _prepare_source_info(source_info)
        if isinstance(merged_source.get("visual_evidence"), list) and isinstance(
            incoming.get("visual_evidence"), list
        ):
            combined_ev = _deduplicate_visual_evidence(
                merged_source["visual_evidence"] + incoming["visual_evidence"]
            )
            merged_source.update(incoming)
            merged_source["visual_evidence"] = combined_ev
        else:
            merged_source.update(incoming)

    visual_notes = (
        merged_source.get("visual_evidence")
        if isinstance(merged_source.get("visual_evidence"), list)
        else None
    )

    now_iso = _utc_now_iso()
    updated_payload: dict[str, Any] = {
        "recipe_id": existing.get("recipe_id") or _extract_recipe_id(normalized),
        "s3_key": normalized,
        "saved_at": existing.get("saved_at") or now_iso,
        "updated_at": now_iso,
        "source_info": merged_source,
        "recipe": recipe_copy,
        "validation": validate_recipe(recipe_copy, visual_notes),
    }

    _write_payload(normalized, updated_payload)
    return normalized


def delete_recipe(s3_key: str) -> bool:
    """Delete a stored recipe by key. Returns True if deleted, False if it did not exist."""
    normalized = _normalize_s3_key(s3_key)

    if _use_local_storage():
        target = _local_path_for_key(normalized)
        if not target.exists():
            return False
        target.unlink()
        return True

    if not _key_exists(normalized):
        return False

    try:
        s3 = _get_s3_client()
        s3.delete_object(Bucket=_get_bucket_name(), Key=normalized)
        return True
    except Exception as exc:
        _handle_s3_error(exc, f"deleting {normalized}")
        return False


def _summarize_payload(s3_key: str, payload: dict[str, Any]) -> dict[str, Any]:
    recipe_data = (
        payload.get("recipe") if isinstance(payload.get("recipe"), dict) else {}
    )
    source_data = (
        payload.get("source_info")
        if isinstance(payload.get("source_info"), dict)
        else {}
    )
    validation_data = (
        payload.get("validation") if isinstance(payload.get("validation"), list) else []
    )
    visual_list = (
        source_data.get("visual_evidence")
        if isinstance(source_data.get("visual_evidence"), list)
        else []
    )

    warning_count = sum(
        1
        for item in validation_data
        if isinstance(item, dict) and item.get("severity") in {"warning", "error"}
    )

    return {
        "s3_key": payload.get("s3_key") or s3_key,
        "recipe_id": payload.get("recipe_id") or _extract_recipe_id(s3_key),
        "title": str(recipe_data.get("title") or "Untitled Recipe"),
        "saved_at": str(payload.get("saved_at") or ""),
        "updated_at": str(payload.get("updated_at") or payload.get("saved_at") or ""),
        "layer": str(recipe_data.get("layer") or "original"),
        "layer_label": str(
            recipe_data.get("layer_label") or "Layer 1 · Honest Original (As Filmed)"
        ),
        "servings": str(recipe_data.get("servings") or ""),
        "visual_evidence_count": len(visual_list),
        "warning_count": warning_count,
    }


def list_recipes() -> list[dict[str, Any]]:
    """Return a newest-first list of saved recipe summaries from local storage or S3."""
    summaries: list[dict[str, Any]] = []

    if _use_local_storage():
        recipes_dir = _get_local_recipes_dir()
        for path in recipes_dir.glob("*.json"):
            s3_key = f"{RECIPES_PREFIX}/{path.name}"
            try:
                payload = json.loads(path.read_text(encoding="utf-8"))
                if isinstance(payload, dict):
                    summaries.append(_summarize_payload(s3_key, payload))
            except (OSError, json.JSONDecodeError):
                continue
    else:
        try:
            s3 = _get_s3_client()
            bucket = _get_bucket_name()
            paginator = s3.get_paginator("list_objects_v2")
            for page in paginator.paginate(Bucket=bucket, Prefix=f"{RECIPES_PREFIX}/"):
                for obj in page.get("Contents", []):
                    key = obj.get("Key", "")
                    if not key.endswith(".json"):
                        continue
                    try:
                        payload = _read_payload(key)
                        if isinstance(payload, dict):
                            summaries.append(_summarize_payload(key, payload))
                    except (FileNotFoundError, json.JSONDecodeError):
                        continue
        except Exception as exc:
            _handle_s3_error(exc, "listing recipes")

    summaries.sort(key=lambda item: item.get("saved_at", ""), reverse=True)
    return summaries


# ---------------------------------------------------------------------------
# Optional Convenience Helpers (for Streamlit UI, Search & Status Checks)
# ---------------------------------------------------------------------------


def search_recipes(query: str, layer: str | None = None) -> list[dict[str, Any]]:
    """Filter saved recipes by case-insensitive title/ingredient substring and optional layer."""
    needle = (query or "").strip().lower()
    target_layer = (layer or "").strip().lower()
    results: list[dict[str, Any]] = []

    for summary in list_recipes():
        if target_layer and summary.get("layer", "").lower() != target_layer:
            continue
        if not needle:
            results.append(summary)
            continue

        if needle in summary.get("title", "").lower():
            results.append(summary)
            continue

        try:
            full = load_recipe(summary["s3_key"])
            ingredients = (full.get("recipe") or {}).get("ingredients") or []
            ingredient_blob = json.dumps(ingredients, ensure_ascii=False).lower()
            if needle in ingredient_blob:
                results.append(summary)
        except Exception:
            continue

    return results


def get_storage_status() -> dict[str, Any]:
    """Return active storage backend configuration (useful for Streamlit sidebar status)."""
    local = _use_local_storage()
    return {
        "mode": "local" if local else "s3",
        "use_local_storage": local,
        "local_dir": str(_get_local_recipes_dir()) if local else None,
        "bucket": None if local else os.getenv("S3_BUCKET_NAME", "").strip() or None,
        "region": None if local else _get_aws_region(),
        "profile": None if local else _get_aws_profile(),
        "endpoint_url": None if local else _get_endpoint_url(),
    }


def build_save_response(
    s3_key: str,
    recipe: dict[str, Any],
    visual_evidence: list[dict[str, Any]] | None = None,
    validation: list[dict[str, str]] | None = None,
) -> dict[str, Any]:
    """Format a save_recipe() key into the rich dictionary expected by frontend backend_adapter.py."""
    local = _use_local_storage()
    storage_label = "local-storage" if local else f"s3://{os.getenv('S3_BUCKET_NAME', '')}"
    title = str(recipe.get("title") or "Untitled Recipe")
    return {
        "reference_id": s3_key,
        "s3_key": s3_key,
        "saved_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
        "storage": storage_label,
        "title": title,
        "visual_evidence": list(visual_evidence or []),
        "validation": list(validation or []),
        "message": f"Saved '{title}' to {storage_label} ({s3_key}).",
    }