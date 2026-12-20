"""Automated UI and integration-contract tests for the redesigned Andaaz Se UI."""

from __future__ import annotations

from pathlib import Path
import sys

import pytest
from streamlit.testing.v1 import AppTest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import backend_adapter  # noqa: E402
import recipe_utils  # noqa: E402

APP_PATH = str(PROJECT_ROOT / "app.py")


# ---------------------------------------------------------------------------
# UI Tests for Redesigned 4-Screen Workflow & Sidebar Navigation
# ---------------------------------------------------------------------------


def test_home_and_about_pages_and_progress_bar() -> None:
    at = AppTest.from_file(APP_PATH, default_timeout=15).run()
    assert not at.exception

    # Sidebar radio contains the 4 expected navigation destinations
    nav_options = at.sidebar.radio[0].options
    assert len(nav_options) == 4
    for expected in ("Home", "Create Recipe", "My Recipes / Recipe Results", "About"):
        assert any(expected in opt for opt in nav_options)
    assert at.button(key="home_start_btn") is not None
    assert at.button(key="home_about_btn") is not None

    # Four-step progress indicator rendered in main content
    assert any("Upload Audio" in m.value and "Final Recipe" in m.value for m in at.markdown)

    # Sidebar brand header HTML must not have 4-space indented lines (which Markdown turns into code blocks)
    brand_md = at.sidebar.markdown[0].value
    assert "as-brand-box" in brand_md
    assert not any(line.startswith("    ") for line in brand_md.splitlines())

    # Navigate to About page
    at.button(key="home_about_btn").click().run()
    assert not at.exception
    assert any("About Andaaz Se" in t.value for t in at.title)


def test_screen_1_empty_state_and_missing_audio_warning() -> None:
    at = AppTest.from_file(APP_PATH, default_timeout=15).run()
    at.button(key="home_start_btn").click().run()

    assert not at.exception
    assert any("Create a Recipe" in t.value for t in at.title)
    assert any("No audio selected yet" in info.value for info in at.info)

    # Clicking Process Audio with no audio shows warning cleanly
    at.button(key="process_audio_btn").click().run()
    assert not at.exception
    assert any("Please upload an audio file" in w.value for w in at.warning)


def test_full_4_screen_workflow_end_to_end() -> None:
    at = AppTest.from_file(APP_PATH, default_timeout=15).run()

    # Screen 1: Select built-in sample & add visual measurement notes -> Process Audio
    at.button(key="home_start_btn").click().run()
    at.selectbox(key="sample_audio_label").set_value(
        "Sample 1: Home-Style Dal Tadka (dal_tadka_sample.wav)"
    ).run()
    at.text_area(key="visual_notes_input").set_value(
        "Medium steel katori (~150 ml) used for dal."
    ).run()
    at.button(key="process_audio_btn").click().run()

    # Should now be on Screen 2: Transcript Preview
    assert not at.exception
    assert any("Transcript Preview" in t.value for t in at.title)
    assert "toor dal" in at.text_area(key="transcript_editor_box").value.lower()

    # Test Regenerate Transcript button
    at.button(key="regen_transcript_btn").click().run()
    assert not at.exception
    assert any("Transcript Preview" in t.value for t in at.title)

    # Edit transcript and click Generate Recipe -> Screen 3
    at.text_area(key="transcript_editor_box").set_value(
        "Take one cup of water, ginger, cardamom, chai patti, sugar, and milk."
    ).run()
    at.button(key="generate_recipe_btn").click().run()

    # Should now be on Screen 3: Review & Edit Quantities
    assert not at.exception
    assert any("Review & Edit Quantities" in t.value for t in at.title)

    # Edit uncertain ingredient quantity (index 1: Fresh ginger) & verify reset/remove
    at.text_input(key="qty_input_1").set_value("2").run()
    at.text_input(key="unit_input_1").set_value("tbsp grated").run()
    assert not at.exception

    # Remove ingredient 0 (Water) and confirm it disappears
    at.button(key="remove_ing_0").click().run()
    assert not at.exception
    assert any("1 ingredient(s) removed" in c.value for c in at.caption)

    # Reset restores removed ingredient and original quantities
    at.button(key="reset_qty_btn").click().run()
    assert not at.exception
    assert at.text_input(key="qty_input_1").value == "1"

    # Re-apply edit to index 1, then Continue to Recipe -> Screen 4
    at.text_input(key="qty_input_1").set_value("2").run()
    at.text_input(key="unit_input_1").set_value("tbsp grated").run()
    at.button(key="continue_recipe_btn").click().run()

    # Should now be on Screen 4: Final Recipe
    assert not at.exception
    assert any("Adrak Elaichi Masala Chai" in m.value for m in at.markdown)
    assert any("2 tbsp grated" in m.value for m in at.markdown)
    assert len(at.download_button) == 2
    assert any("2 tbsp grated Fresh ginger" in c.value for c in at.code)

    # Save Recipe and verify reference confirmation + My Recipes history
    at.button(key="save_recipe_btn").click().run()
    assert not at.exception
    assert any("andaaz-" in s.value for s in at.success)

    at.sidebar.radio[0].set_value("My Recipes / Recipe Results").run()
    assert not at.exception
    assert any("Saved in This Session" in m.value for m in at.markdown)


def test_my_recipes_empty_state_when_visited_directly() -> None:
    at = AppTest.from_file(APP_PATH, default_timeout=15).run()
    at.sidebar.radio[0].set_value("My Recipes / Recipe Results").run()

    assert not at.exception
    assert any("No recipe ready yet" in info.value for info in at.info)
    assert at.button(key="empty_step4_create_btn") is not None


def test_live_backend_missing_modules_shows_clear_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(backend_adapter, "_load_real_backend", lambda: None)
    monkeypatch.setattr(backend_adapter, "_load_real_transcribe_fn", lambda: None)

    at = AppTest.from_file(APP_PATH, default_timeout=15).run()
    at.sidebar.toggle[0].set_value(False).run()

    assert any("Live Backend is selected" in w.value for w in at.sidebar.warning)

    at.button(key="home_start_btn").click().run()
    at.selectbox(key="sample_audio_label").set_value(
        "Sample 1: Home-Style Dal Tadka (dal_tadka_sample.wav)"
    ).run()
    at.button(key="process_audio_btn").click().run()

    assert not at.exception
    assert any("Real backend transcription module was not found" in e.value for e in at.error)


# ---------------------------------------------------------------------------
# Unit Tests for Backend Adapter & Recipe Utilities
# ---------------------------------------------------------------------------


def test_backend_adapter_normalizes_string_and_dict_contracts() -> None:
    t_str = backend_adapter._normalize_transcript("  One cup rice  ")
    assert t_str["text"] == "One cup rice"

    t_dict = backend_adapter._normalize_transcript({"transcript": "Two cups dal", "language": "hi-IN"})
    assert t_dict["text"] == "Two cups dal"
    assert t_dict["language"] == "hi-IN"

    recipe = backend_adapter._normalize_recipe(
        {
            "title": "Jeera Rice",
            "ingredients": [{"name": "Basmati rice", "quantity": "1", "unit": "cup"}],
            "steps": ["Wash rice", "Cook with cumin"],
        }
    )
    assert recipe["title"] == "Jeera Rice"
    assert recipe["ingredients"][0]["uncertain"] is False

    ref = backend_adapter._normalize_save_ref("rec-123")
    assert ref["reference_id"] == "rec-123"


def test_backend_adapter_error_handling() -> None:
    with pytest.raises(ValueError):
        backend_adapter.transcribe_audio(None, use_mock=True)

    with pytest.raises(ValueError):
        backend_adapter.generate_recipe("   ", {}, use_mock=True)

    class BadFile:
        name = "broken.bad"

    with pytest.raises(RuntimeError):
        backend_adapter.transcribe_audio(BadFile(), use_mock=True)


def test_recipe_utils_confidence_badges_edit_and_remove() -> None:
    assert recipe_utils.get_ingredient_confidence_status(
        {"name": "Haldi", "quantity": "1/2", "unit": "tsp", "uncertain": False}
    ) == ("confirmed", "Confirmed")

    assert recipe_utils.get_ingredient_confidence_status(
        {"name": "Dal", "quantity": "1", "unit": "katori", "uncertain": True}
    ) == ("estimated", "Estimated")

    assert recipe_utils.get_ingredient_confidence_status(
        {"name": "Salt", "quantity": "1", "unit": "tsp (to taste)", "uncertain": True}
    ) == ("needs_confirmation", "Needs confirmation")

    sample = {
        "title": "Test Poha",
        "description": "Quick breakfast.",
        "servings": "2",
        "prep_time": "5 mins",
        "cook_time": "10 mins",
        "ingredients": [
            {"name": "Flattened rice", "quantity": "1", "unit": "katori", "uncertain": True},
            {"name": "Mustard seeds", "quantity": "1/2", "unit": "tsp", "uncertain": False},
        ],
        "steps": ["Rinse poha", "Temper mustard seeds"],
        "tips": ["Serve hot with lemon."],
    }

    edited = recipe_utils.apply_quantity_edits(
        sample,
        {0: {"quantity": "120", "unit": "g"}},
        removed_indices={1},
    )
    assert len(edited["ingredients"]) == 1
    assert edited["ingredients"][0]["edited_by_user"] is True
    md = recipe_utils.recipe_to_markdown(edited)
    assert "# Test Poha" in md
    assert "120 g Flattened rice (confirmed)" in md
    assert "Mustard seeds" not in md


def test_real_backend_wiring_via_custom_module(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify backend_adapter delegates to teammates' module when present."""
    backend_pkg = tmp_path / "backend"
    backend_pkg.mkdir()
    (backend_pkg / "__init__.py").write_text(
        "def transcribe_audio(file):\n"
        "    return {'text': 'Real transcript from AWS', 'language': 'en-IN'}\n"
        "def generate_recipe(transcript, visual_notes):\n"
        "    return {\n"
        "        'title': 'Real Agent Recipe',\n"
        "        'ingredients': [{'name': 'Rice', 'quantity': '1', 'unit': 'cup', 'uncertain': False}],\n"
        "        'steps': ['Cook rice.'],\n"
        "    }\n"
        "def save_recipe(recipe, source_info):\n"
        "    return {'reference_id': 'aws-999', 'message': 'Saved to DynamoDB'}\n",
        encoding="utf-8",
    )

    monkeypatch.syspath_prepend(str(tmp_path))
    monkeypatch.delitem(sys.modules, "backend", raising=False)
    try:
        assert backend_adapter.real_backend_available() is True

        t_res = backend_adapter.transcribe_audio(object(), use_mock=False)
        assert t_res["text"] == "Real transcript from AWS"

        r_res = backend_adapter.generate_recipe(t_res["text"], {}, use_mock=False)
        assert r_res["title"] == "Real Agent Recipe"

        s_res = backend_adapter.save_recipe(r_res, {"audio_filename": "clip.wav"}, use_mock=False)
        assert s_res["reference_id"] == "aws-999"
    finally:
        sys.modules.pop("backend", None)


# ---------------------------------------------------------------------------
# Tests for Two-Layer Architecture & Interactive Cook-Along Mode
# ---------------------------------------------------------------------------


def test_adapt_recipe_my_touch_dietary_allergies_taste_scaling_and_pantry() -> None:
    chai = backend_adapter.generate_recipe(
        "One cup water, ginger, cardamom, chai patti, sugar, whole milk.",
        {},
        use_mock=True,
    )
    prefs = {
        "dietary_tags": ["Dairy-Free", "Nut-Free", "Low-Sugar"],
        "allergies": ["Tree Nuts"],
        "allergy_other": "",
        "spice_level": "Mild",
        "oil_level": "As Filmed",
        "salt_level": "As Filmed",
        "target_servings": 4,
        "pantry_substitutes": "cardamom -> cinnamon",
    }
    adapted, changes = recipe_utils.adapt_recipe_my_touch(chai, prefs)
    assert adapted["layer"] == "adapted"
    assert adapted["servings"] == "4 cups"

    names = [i["name"].lower() for i in adapted["ingredients"]]
    # Nut-free + dairy-free should choose oat/soy milk, NOT almond milk
    assert any("oat milk" in n for n in names)
    assert not any("almond" in n for n in names)
    # Pantry swap applied
    assert any("cinnamon" in n for n in names)
    # Changelog records scaling, dietary swap, low-sugar, spice, and pantry swap
    categories = {c["category"] for c in changes}
    assert "Scaling" in categories
    assert "Dietary / Allergy" in categories
    assert "Pantry" in categories
    assert "Taste / Diet" in categories

    # Markdown includes Layer 2 changelog section
    md = recipe_utils.recipe_to_markdown(adapted)
    assert "What Changed from Original (Layer 1)" in md


def test_adapt_recipe_dal_vegan_gluten_free_less_oil_low_salt() -> None:
    dal = backend_adapter.generate_recipe(
        "One katori toor dal, water, haldi, namak swaad anusaar, ghee, jeera, hing, garlic, red chillies, dhaniya.",
        {},
        use_mock=True,
    )
    prefs = {
        "dietary_tags": ["Vegan", "Gluten-Free", "Jain (No Onion/Garlic)"],
        "allergies": [],
        "allergy_other": "",
        "spice_level": "Spicy",
        "oil_level": "Less Oil / Lighter",
        "salt_level": "Low Salt",
        "target_servings": 0,
        "pantry_substitutes": "",
    }
    adapted, changes = recipe_utils.adapt_recipe_my_touch(dal, prefs)
    ing_by_orig = {c["ingredient"].lower(): c for c in changes}
    assert any("ghee" in k for k in ing_by_orig)
    assert any("hing" in k or "asafoetida" in k for k in ing_by_orig)
    assert any("garlic" in k for k in ing_by_orig)
    assert any("salt" in k for k in ing_by_orig)
    assert any("chill" in k for k in ing_by_orig)


def test_step_timers_visual_cues_and_troubleshoot_qa() -> None:
    timers = recipe_utils.extract_step_timers("Sauté 3 mins until translucent, then simmer 30 seconds.")
    assert len(timers) == 2
    assert timers[0]["seconds"] == 180
    assert timers[0]["cue"] == "until translucent"
    assert timers[1]["seconds"] == 30

    dal = backend_adapter.generate_recipe(
        "One katori toor dal with water, haldi, salt, ghee, jeera, hing, garlic, chillies, coriander.",
        {},
        use_mock=True,
    )
    watery_ans = recipe_utils.answer_troubleshoot_question("my gravy got too watery, how do I fix it?", dal)
    assert "simmer uncovered" in watery_ans.lower()

    scale_ans = recipe_utils.answer_troubleshoot_question("can I scale this from 2 to 5 servings?", dal)
    assert "×2.50" in scale_ans
    assert "Toor dal" in scale_ans

    salty_ans = recipe_utils.answer_troubleshoot_question("too salty!", dal)
    assert "lemon" in salty_ans.lower() or "dilute" in salty_ans.lower()


def test_two_layer_toggle_and_cook_along_ui_flow() -> None:
    at = AppTest.from_file(APP_PATH, default_timeout=15).run()

    # Screen 1: set My Touch preferences BEFORE generating recipe
    at.button(key="home_start_btn").click().run()
    at.selectbox(key="sample_audio_label").set_value(
        "Sample 1: Home-Style Dal Tadka (dal_tadka_sample.wav)"
    ).run()
    at.multiselect(key="mytouch_s1_diet").set_value(["Vegan", "Nut-Free"]).run()
    at.selectbox(key="mytouch_s1_oil").set_value("Less Oil / Lighter").run()
    at.number_input(key="mytouch_s1_servings").set_value(5).run()
    at.button(key="process_audio_btn").click().run()
    assert not at.exception

    # Screen 2 -> Screen 3 -> Screen 4
    at.button(key="generate_recipe_btn").click().run()
    assert not at.exception
    at.button(key="continue_recipe_btn").click().run()
    assert not at.exception

    # Layer 1 is default: shows Honest Original flags & andaaz phrasing
    assert any("Flagged Missing / Unclear Details" in m.value for m in at.markdown)
    assert any("As filmed:" in m.value for m in at.markdown)
    assert len(at.download_button) == 2

    # Toggle to Layer 2: My Touch (Adapted)
    at.radio(key="recipe_layer_toggle").set_value("Layer 2: My Touch (Adapted)").run()
    assert not at.exception
    assert any("What Changed from Original" in sub.value for sub in at.subheader)
    assert any("Neutral cooking oil or coconut oil" in m.value for m in at.markdown)
    assert any("5 servings" in m.value for m in at.markdown)
    assert len(at.download_button) == 2

    # Cook-Along mode: check step 0 and confirm progress updates
    at.checkbox(key="cook_check_0").set_value(True).run()
    assert not at.exception
    assert at.progress[0].value > 0
    assert "1 of" in at.progress[0].proto.text

    # Reset Checkmarks clears checked step
    at.button(key="reset_cook_checks_btn").click().run()
    assert not at.exception
    assert at.checkbox(key="cook_check_0").value is False

    # Troubleshoot Q&A: quick prompt + free-text scaling question + clear
    at.button(key="quick_qa_btn_0").click().run()
    assert not at.exception
    assert any("watery" in m.value.lower() for m in at.markdown)

    at.text_input(key="troubleshoot_question_input").set_value(
        "can I scale this from 2 to 5 servings?"
    ).run()
    at.button(key="ask_troubleshoot_btn").click().run()
    assert not at.exception
    assert any("×2.50" in m.value for m in at.markdown)

    at.button(key="clear_qa_btn").click().run()
    assert not at.exception
    assert any("No mid-cook questions asked yet" in c.value for c in at.caption)


def test_integrated_repo_modules_and_schema_bridge(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify backend_adapter wires audio_pipeline, src.recipe_agent, and storage with matching schemas."""
    assert backend_adapter.real_backend_available() is True

    monkeypatch.setenv("LLM_PROVIDER", "mock")
    recipe = backend_adapter.generate_recipe(
        "Heat 2 tbsp oil, add 1 tsp jeera, 2 medium onions, 200 g paneer, salt swadanusar.",
        {"text": "Medium steel katori used for oil measurement."},
        use_mock=False,
    )
    assert recipe["title"] == "Homestyle Paneer Bhurji"
    assert isinstance(recipe["ingredients"], list) and len(recipe["ingredients"]) == 5
    assert any(i["uncertain"] for i in recipe["ingredients"])
    assert isinstance(recipe["steps"], list) and all(isinstance(s, str) for s in recipe["steps"])
    assert any("until" in s for s in recipe["steps"])
    assert len(recipe["unclear_steps"]) >= 1
    assert any("Visual note included:" in t for t in recipe["tips"])

    answer, used_live = backend_adapter.ask_cooking_assistant(
        "Too watery, how to fix?",
        recipe,
        preferences={"dietary_tags": ["Vegetarian"]},
        use_mock=False,
    )
    assert used_live is True
    assert "Homestyle Paneer Bhurji" in answer


def test_adapt_mughlai_chicken_vegan_replaces_chicken_and_all_dairy() -> None:
    mughlai_chicken = {
        "title": "Mughlai Chicken",
        "description": "Rich Mughlai chicken curry with creamy spiced gravy.",
        "servings": "4 servings",
        "ingredients": [
            {"name": "Boneless chicken thighs", "quantity": "500", "unit": "g", "uncertain": False},
            {"name": "Dahi (thick yogurt)", "quantity": "1/2", "unit": "cup", "uncertain": False},
            {"name": "Ghee", "quantity": "2", "unit": "tbsp", "uncertain": False},
            {"name": "Fresh cream (malai)", "quantity": "1/4", "unit": "cup", "uncertain": False},
            {"name": "Butter", "quantity": "1", "unit": "tbsp", "uncertain": False},
            {"name": "Cashews", "quantity": "10", "unit": "whole", "uncertain": False},
        ],
        "steps": [
            "Marinate chicken with dahi and spices for 20 mins.",
            "Heat ghee and butter, sear chicken pieces until golden.",
            "Stir in cashew paste and finish with fresh cream.",
        ],
        "tips": [],
        "unclear_steps": [],
    }
    prefs = {
        **recipe_utils.default_my_touch_prefs(),
        "dietary_tags": ["Vegan"],
    }
    adapted, changes = recipe_utils.adapt_recipe_my_touch(mughlai_chicken, prefs)

    assert "chicken" not in adapted["title"].lower()
    assert "vegan" in adapted["title"].lower()

    names = [i["name"].lower() for i in adapted["ingredients"]]
    for forbidden in ("chicken", "dahi", "yogurt", "ghee", "malai", "butter"):
        if forbidden == "butter":
            assert all("butter" not in n or "vegan butter" in n for n in names), names
        elif forbidden == "yogurt":
            assert all("soy" in n or "coconut" in n or "yogurt" not in n for n in names), names
        else:
            assert all(forbidden not in n for n in names), names

    steps_text = " ".join(adapted["steps"]).lower()
    assert "chicken" not in steps_text
    assert "dahi" not in steps_text
    assert "ghee" not in steps_text
    assert len(changes) == 5

    # Vegetarian (non-vegan) still replaces chicken while keeping dairy
    veg_prefs = {**recipe_utils.default_my_touch_prefs(), "dietary_tags": ["Vegetarian"]}
    veg_adapted, _ = recipe_utils.adapt_recipe_my_touch(mughlai_chicken, veg_prefs)
    veg_names = [i["name"].lower() for i in veg_adapted["ingredients"]]
    assert all("chicken" not in n for n in veg_names)
    assert any("paneer" in n for n in veg_names)
    assert any("ghee" in n for n in veg_names)


def test_live_adapt_recipe_uses_strands_agent_and_caches(monkeypatch: pytest.MonkeyPatch) -> None:
    import src.recipe_agent as recipe_agent
    from src.schemas import AdaptedRecipe, CookingStep, IngredientItem, IngredientSwap

    backend_adapter._ADAPT_CACHE.clear()
    monkeypatch.setenv("LLM_PROVIDER", "bedrock")

    calls = {"count": 0}

    def fake_adapt(recipe_ctx, user_prefs):
        calls["count"] += 1
        assert "Vegan" in user_prefs.dietary_tags
        return AdaptedRecipe(
            adapted_title="Mughlai Tofu & Soya Masala (Vegan)",
            target_servings="2 servings",
            ingredients=[
                IngredientItem(name="Soya chunks", quantity="200 g", is_estimated=False),
                IngredientItem(name="Coconut cream", quantity="1/4 cup", is_estimated=False),
            ],
            steps=[
                CookingStep(step_number=1, instruction="Simmer soya chunks in coconut cream gravy.", duration_minutes=8)
            ],
            changes_made=[
                IngredientSwap(
                    original_ingredient="Chicken",
                    replacement_ingredient="Soya chunks",
                    reason="Vegan preference",
                )
            ],
            chef_tip="Press soya chunks dry before adding to the masala.",
        )

    monkeypatch.setattr(recipe_agent, "adapt_recipe", fake_adapt)

    base = {
        "title": "Mughlai Chicken",
        "servings": "2 servings",
        "ingredients": [{"name": "Chicken", "quantity": "200", "unit": "g", "uncertain": False}],
        "steps": ["Cook chicken in cream."],
    }
    prefs = {**recipe_utils.default_my_touch_prefs(), "dietary_tags": ["Vegan"]}

    adapted1, changes1 = backend_adapter.adapt_recipe(base, prefs, use_mock=False)
    adapted2, changes2 = backend_adapter.adapt_recipe(base, prefs, use_mock=False)

    assert calls["count"] == 1  # cached on repeated Streamlit render
    assert adapted1["title"] == "Mughlai Tofu & Soya Masala (Vegan)"
    assert adapted2["title"] == adapted1["title"]
    assert changes1[0]["to"] == "Soya chunks"
    assert changes2 == changes1
