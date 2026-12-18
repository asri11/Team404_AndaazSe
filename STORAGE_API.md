# AndaazSe Storage & Visual Evidence API

Quick integration guide for `visual_evidence.py` and `recipe_storage.py`.

## Setup

1. Install dependencies:
   ```powershell
   python -m pip install -r requirements.txt
   ```
2. Copy `.env.example` to `.env`:
   - **Offline / Local Mode (default):** Keep `USE_LOCAL_STORAGE=true`. Files save under `.local_storage/`.
   - **AWS S3 Mode:** Run `aws configure`, then set `USE_LOCAL_STORAGE=false`, `AWS_REGION`, and `S3_BUCKET_NAME` in `.env`. No code changes required.

---

## 1. Visual Evidence (`visual_evidence.py`)

### `store_visual_evidence(photo, note: str, stage_id: str | None = None) -> dict`
Saves an optional photo + note linked to a cooking stage.
- `photo`: Accepts Streamlit's `st.file_uploader` / `st.camera_input` object, raw `bytes`, or `None`.
- `stage_id`: Optional stage identifier (e.g., `"step_2"`). If omitted, defaults to `"unplaced"` (`is_placed: False`).

```python
from visual_evidence import store_visual_evidence

ref = store_visual_evidence(uploaded_file, "Small steel katori (~150 ml)", stage_id="step_2")
# Returns:
# {
#   "evidence_id": "407274d5",
#   "stage_id": "step_2",
#   "is_placed": True,
#   "note": "Small steel katori (~150 ml)",
#   "photo_s3_key": "visual-evidence/step_2/407274d5_katori.jpg",
#   "source": "user_provided_visual_context",
#   "created_at": "2026-12-18T06:30:00+00:00"
# }
```

### `load_visual_evidence(photo_s3_key: str) -> bytes`
Fetches raw image bytes back for display (e.g., `st.image(load_visual_evidence(key))`).

---

## 2. Recipe Storage & Validation (`recipe_storage.py`)

### `save_recipe(recipe: dict, source_info: dict | None = None) -> str`
Saves a structured recipe + metadata (such as `visual_evidence` refs) and returns its storage key (e.g., `"recipes/a78e8e63.json"`).

### `load_recipe(s3_key: str) -> dict`
Returns the full stored payload:
`{"recipe_id", "saved_at", "source_info", "recipe"}` (plus `"updated_at"` if edited).

### `list_recipes() -> list[dict]`
Returns saved recipe summaries sorted newest-first:
`[{"s3_key", "recipe_id", "title", "saved_at"}, ...]`

### `update_recipe(s3_key: str, recipe: dict, source_info: dict | None = None) -> dict`
Overwrites an existing recipe JSON in place so edits on the review screen do not create duplicate entries.

### `validate_recipe(recipe: dict, visual_notes: list | None = None) -> list[dict]`
Checks for missing titles/steps/ingredients, vague *andaaz* quantities (`thoda`, `chutki`, `katori`, `swadanusar`, `approx`, etc.), and unplaced or blank visual notes.

```python
from recipe_storage import validate_recipe

warnings = validate_recipe(recipe, visual_notes=[ref])
# Returns a list of UI-ready dicts (empty list if clean):
# [{"field": "ingredients", "severity": "warning", "message": "Uncertain quantity needs user review: Milk - thoda sa"}]
# Severity levels: "error" | "warning" | "info"
```

---

## Running Tests

```powershell
python -m pytest -v tests/test_storage.py
```