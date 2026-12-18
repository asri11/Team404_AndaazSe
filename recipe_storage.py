import json
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path
import boto3
from dotenv import load_dotenv

load_dotenv()

LOCAL_ROOT = Path(".local_storage")


def _use_local() -> bool:
    return os.getenv("USE_LOCAL_STORAGE", "true").lower() == "true"


def _get_s3():
    bucket = os.getenv("S3_BUCKET_NAME")
    region = os.getenv("AWS_REGION", "ap-south-1")
    if not bucket:
        raise ValueError("S3_BUCKET_NAME is missing in .env")
    return boto3.client("s3", region_name=region), bucket


def save_recipe(recipe: dict, source_info: dict | None = None) -> str:
    """Save structured recipe JSON + source metadata and return its storage key."""
    recipe_id = str(uuid.uuid4())[:8]
    s3_key = f"recipes/{recipe_id}.json"

    payload = {
        "recipe_id": recipe_id,
        "saved_at": datetime.now(timezone.utc).isoformat(),
        "source_info": source_info or {},
        "recipe": recipe,
    }
    raw_bytes = json.dumps(payload, indent=2, ensure_ascii=False).encode("utf-8")

    if _use_local():
        target = LOCAL_ROOT / s3_key
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw_bytes)
    else:
        s3, bucket = _get_s3()
        s3.put_object(
            Bucket=bucket,
            Key=s3_key,
            Body=raw_bytes,
            ContentType="application/json",
        )

    return s3_key


def load_recipe(s3_key: str) -> dict:
    """Load a previously saved recipe payload by key."""
    if _use_local():
        target = LOCAL_ROOT / s3_key
        return json.loads(target.read_text(encoding="utf-8"))

    s3, bucket = _get_s3()
    response = s3.get_object(Bucket=bucket, Key=s3_key)
    return json.loads(response["Body"].read().decode("utf-8"))


def validate_recipe(recipe: dict, visual_notes: list | None = None) -> list[dict]:
    """Flag missing fields, vague andaaz quantities, and visual evidence issues for UI review."""
    warnings = []

    title = str(recipe.get("title") or "").strip()
    if not title:
        warnings.append({
            "field": "title",
            "severity": "error",
            "message": "Missing recipe title.",
        })

    steps = [s for s in (recipe.get("steps") or []) if str(s).strip()]
    if not steps:
        warnings.append({
            "field": "steps",
            "severity": "error",
            "message": "No cooking steps found.",
        })

    ingredients = [i for i in (recipe.get("ingredients") or []) if str(i).strip()]
    if not ingredients:
        warnings.append({
            "field": "ingredients",
            "severity": "warning",
            "message": "No ingredients listed.",
        })

    vague_terms = (
        "thoda", "thodi", "chutki", "pinch", "katori", "approx",
        "andaz", "andaaz", "little", "to taste", "swadanusar",
        "unknown", "as needed", "as required", "mutthi", "handful",
    )
    for item in ingredients:
        display = json.dumps(item, ensure_ascii=False) if isinstance(item, dict) else str(item)
        if any(term in display.lower() for term in vague_terms):
            warnings.append({
                "field": "ingredients",
                "severity": "warning",
                "message": f"Uncertain quantity needs user review: {display}",
            })

    for ref in visual_notes or []:
        note = str(ref.get("note") or "").strip()
        is_unplaced = ref.get("stage_id") == "unplaced" or not ref.get("is_placed", True)
        if is_unplaced:
            warnings.append({
                "field": "visual_evidence",
                "severity": "warning",
                "message": f"Unplaced visual note: '{note or '(no note text)'}'",
            })
        elif not note:
            warnings.append({
                "field": "visual_evidence",
                "severity": "info",
                "message": f"Visual evidence '{ref.get('evidence_id', 'unknown')}' has no description note.",
            })

    return warnings

def list_recipes() -> list[dict]:
    """Return saved recipe summaries sorted newest-first."""
    if _use_local():
        recipes_dir = LOCAL_ROOT / "recipes"
        if not recipes_dir.exists():
            return []
        keys = [f"recipes/{p.name}" for p in recipes_dir.glob("*.json")]
    else:
        s3, bucket = _get_s3()
        response = s3.list_objects_v2(Bucket=bucket, Prefix="recipes/")
        keys = [
            obj["Key"]
            for obj in response.get("Contents", [])
            if obj["Key"].endswith(".json")
        ]

    summaries = []
    for key in keys:
        data = load_recipe(key)
        summaries.append({
            "s3_key": key,
            "recipe_id": data.get("recipe_id"),
            "title": data.get("recipe", {}).get("title", "Untitled Recipe"),
            "saved_at": data.get("updated_at") or data.get("saved_at", ""),
        })

    summaries.sort(key=lambda item: item["saved_at"], reverse=True)
    return summaries


def update_recipe(s3_key: str, recipe: dict, source_info: dict | None = None) -> dict:
    """Overwrite an existing recipe JSON in place so edits don't create duplicates."""
    existing = load_recipe(s3_key)
    existing["recipe"] = recipe
    if source_info is not None:
        existing["source_info"] = source_info
    existing["updated_at"] = datetime.now(timezone.utc).isoformat()

    raw_bytes = json.dumps(existing, indent=2, ensure_ascii=False).encode("utf-8")

    if _use_local():
        target = LOCAL_ROOT / s3_key
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw_bytes)
    else:
        s3, bucket = _get_s3()
        s3.put_object(
            Bucket=bucket,
            Key=s3_key,
            Body=raw_bytes,
            ContentType="application/json",
        )

    return existing