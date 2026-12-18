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


def store_visual_evidence(photo, note: str, stage_id: str | None = None) -> dict:
    """Save an optional photo + note locally or to private S3 and return metadata."""
    clean_note = (note or "").strip()
    clean_stage = (stage_id or "").strip() or "unplaced"
    evidence_id = str(uuid.uuid4())[:8]
    photo_s3_key = None

    if photo is not None:
        filename = getattr(photo, "name", "photo.jpg")
        file_bytes = photo.getvalue() if hasattr(photo, "getvalue") else photo
        content_type = getattr(photo, "type", "image/jpeg") or "image/jpeg"
        photo_s3_key = f"visual-evidence/{clean_stage}/{evidence_id}_{filename}"

        if _use_local():
            target = LOCAL_ROOT / photo_s3_key
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(file_bytes)
        else:
            s3, bucket = _get_s3()
            s3.put_object(
                Bucket=bucket,
                Key=photo_s3_key,
                Body=file_bytes,
                ContentType=content_type,
            )

    return {
        "evidence_id": evidence_id,
        "stage_id": clean_stage,
        "is_placed": clean_stage != "unplaced",
        "note": clean_note,
        "photo_s3_key": photo_s3_key,
        "source": "user_provided_visual_context",
        "created_at": datetime.now(timezone.utc).isoformat(),
    }

def load_visual_evidence(photo_s3_key: str) -> bytes:
    """Load saved visual evidence image bytes by storage key."""
    if not photo_s3_key:
        raise ValueError("photo_s3_key is required")

    if _use_local():
        target = LOCAL_ROOT / photo_s3_key
        if not target.exists():
            raise FileNotFoundError(f"Visual evidence not found: {photo_s3_key}")
        return target.read_bytes()

    s3, bucket = _get_s3()
    response = s3.get_object(Bucket=bucket, Key=photo_s3_key)
    return response["Body"].read()