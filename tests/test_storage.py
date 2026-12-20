import pytest
import recipe_storage
import visual_evidence
from visual_evidence import store_visual_evidence, load_visual_evidence
from recipe_storage import save_recipe, load_recipe, list_recipes, update_recipe, validate_recipe


class FakeUploadedFile:
    """Mimics Streamlit's st.file_uploader / st.camera_input object."""
    def __init__(self, name: str, data: bytes, mime: str = "image/jpeg"):
        self.name = name
        self._data = data
        self.type = mime

    def getvalue(self) -> bytes:
        return self._data


@pytest.fixture(autouse=True)
def isolated_local_storage(tmp_path, monkeypatch):
    """Route all test reads/writes to a temporary folder so .local_storage stays clean."""
    monkeypatch.setenv("USE_LOCAL_STORAGE", "true")
    monkeypatch.setattr(visual_evidence, "LOCAL_ROOT", tmp_path)
    monkeypatch.setattr(recipe_storage, "LOCAL_STORAGE_DIR", tmp_path)
    monkeypatch.delenv("LOCAL_STORAGE_DIR", raising=False)


def test_visual_evidence_store_and_load():
    uploaded = FakeUploadedFile("katori.jpg", b"\xff\xd8\xff\xe0sample-photo-bytes")
    placed = store_visual_evidence(uploaded, "Small steel katori (~150 ml)", stage_id="step_2")

    assert placed["photo_s3_key"] is not None
    assert placed["photo_s3_key"].endswith("_katori.jpg")
    assert placed["is_placed"] is True
    assert placed["source"] == "user_provided_visual_context"
    assert load_visual_evidence(placed["photo_s3_key"]) == b"\xff\xd8\xff\xe0sample-photo-bytes"

    unplaced = store_visual_evidence(None, "One pinch of hing with 3 fingers")
    assert unplaced["stage_id"] == "unplaced"
    assert unplaced["is_placed"] is False
    assert unplaced["photo_s3_key"] is None

    with pytest.raises(FileNotFoundError):
        load_visual_evidence("visual-evidence/step_1/does_not_exist.jpg")


def test_recipe_save_load_update_and_list():
    recipe_1 = {
        "title": "Dadi's Gajar Ka Halwa",
        "ingredients": ["Carrots - 1 kg", "Milk - 500 ml"],
        "steps": ["Grate carrots and cook until glossy."],
    }
    recipe_2 = {
        "title": "Kanda Poha",
        "ingredients": ["Poha - 2 cups", "Onion - 1 medium"],
        "steps": ["Rinse poha and temper with mustard seeds and onion."],
    }

    key_1 = save_recipe(recipe_1, {"visual_evidence": []})
    save_recipe(recipe_2)

    loaded = load_recipe(key_1)
    assert loaded["recipe"]["title"] == "Dadi's Gajar Ka Halwa"

    items = list_recipes()
    assert len(items) == 2
    assert {item["title"] for item in items} == {"Dadi's Gajar Ka Halwa", "Kanda Poha"}

    edited = {**recipe_1, "title": "Dadi's Gajar Ka Halwa (Reviewed)"}
    updated = load_recipe(update_recipe(key_1, edited))
    assert updated["recipe"]["title"] == "Dadi's Gajar Ka Halwa (Reviewed)"
    assert "updated_at" in updated
    assert load_recipe(key_1)["recipe"]["title"] == "Dadi's Gajar Ka Halwa (Reviewed)"
    assert len(list_recipes()) == 2


def test_validate_recipe_structured_warnings():
    messy_recipe = {
        "title": "   ",
        "ingredients": ["Milk - thoda sa", {"item": "Salt", "qty": "swadanusar"}],
        "steps": [],
    }
    notes = [
        {"evidence_id": "e1", "stage_id": "unplaced", "is_placed": False, "note": ""},
        {"evidence_id": "e2", "stage_id": "step_1", "is_placed": True, "note": "   "},
    ]

    warnings = validate_recipe(messy_recipe, notes)
    fields_and_severities = {(w["field"], w["severity"]) for w in warnings}
    assert ("title", "error") in fields_and_severities
    assert ("steps", "error") in fields_and_severities
    assert ("ingredients", "warning") in fields_and_severities
    assert ("visual_evidence", "info") in fields_and_severities

    clean_recipe = {
        "title": "Dal Tadka",
        "ingredients": ["Toor dal - 1 cup", "Water - 3 cups"],
        "steps": ["Pressure cook dal for 3 whistles."],
    }
    clean_notes = [{"evidence_id": "e3", "stage_id": "step_1", "is_placed": True, "note": "200 ml cup"}]
    assert validate_recipe(clean_recipe, clean_notes) == []