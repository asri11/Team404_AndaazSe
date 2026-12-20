"""Temporary mock backend functions for Andaaz Se.

These functions simulate the agreed backend contracts so you can build, run,
and test the Streamlit frontend before teammates finish their AWS/agent modules.
Do NOT put real AWS or LLM logic here.
"""

from __future__ import annotations

from datetime import datetime, timezone
import time
import uuid

import recipe_utils


def transcribe_audio(file) -> dict:
    """Mock transcription of a spoken cooking audio clip.

    Contract:
        transcribe_audio(file) -> transcript result (dict or str)
    """
    # Small delay to make the Streamlit processing status visible during demos.
    time.sleep(0.4)

    filename = getattr(file, "name", "recorded_audio.wav")

    if filename.lower().endswith(".bad"):
        raise RuntimeError("Mock transcription error: unsupported or corrupted audio.")

    lower_name = filename.lower()
    if "chai" in lower_name:
        return {
            "text": (
                "Start with one cup of water in a saucepan. Add a small piece of crushed "
                "ginger, about one inch, and two crushed green cardamoms. Put two teaspoons "
                "of chai patti and andaaz se sugar, maybe two spoons. Once it boils nicely, "
                "pour in one cup of milk and simmer until it turns a rich caramel colour."
            ),
            "language": "en-IN (Hinglish)",
            "confidence": 0.94,
            "duration_seconds": 32,
            "source_filename": filename,
        }

    return {
        "text": (
            "Take about one steel katori of toor dal, wash it two or three times, and put "
            "it in the pressure cooker with three katoris of water, half a spoon of haldi, "
            "and namak swaad anusaar. Give it three whistles. For the tadka, heat a "
            "generous spoon of ghee in a small pan, add jeera until it crackles, then "
            "put a pinch of hing, chopped garlic, and two dried red chillies. Pour the "
            "tadka over the cooked dal and finish with a mutthi of fresh dhaniya."
        ),
        "language": "en-IN (Hinglish)",
        "confidence": 0.91,
        "duration_seconds": 46,
        "source_filename": filename,
    }


def generate_recipe(transcript: str, visual_notes: dict | None = None) -> dict:
    """Mock recipe generation from a transcript and optional visual notes.

    Contract:
        generate_recipe(transcript, visual_notes) -> recipe dictionary
    """
    time.sleep(0.5)

    if not transcript or not transcript.strip():
        raise ValueError("Transcript is empty. Please provide audio or transcript text.")

    visual_notes = visual_notes or {}
    note_text = (visual_notes.get("text") or "").strip()
    images = visual_notes.get("images") or []
    image_names = [getattr(img, "name", "photo") for img in images]

    lower_transcript = transcript.lower()
    if "chai" in lower_transcript or "milk" in lower_transcript:
        recipe = {
            "title": "Adrak Elaichi Masala Chai",
            "description": (
                "Warm, spiced Indian milk tea brewed with fresh crushed ginger and green cardamom."
            ),
            "servings": "2 cups",
            "prep_time": "3 mins",
            "cook_time": "8 mins",
            "ingredients": [
                {
                    "name": "Water",
                    "quantity": "1",
                    "unit": "cup",
                    "uncertain": False,
                    "original_phrase": "one cup of water",
                    "note": "",
                },
                {
                    "name": "Fresh ginger (adrak), crushed",
                    "quantity": "1",
                    "unit": "inch piece",
                    "uncertain": True,
                    "original_phrase": "about one inch",
                    "note": "Adjust based on how strong you like the ginger kick.",
                },
                {
                    "name": "Green cardamom (elaichi), crushed",
                    "quantity": "2",
                    "unit": "pods",
                    "uncertain": False,
                    "original_phrase": "two crushed green cardamoms",
                    "note": "",
                },
                {
                    "name": "Black tea leaves (chai patti)",
                    "quantity": "2",
                    "unit": "tsp",
                    "uncertain": False,
                    "original_phrase": "two teaspoons of chai patti",
                    "note": "",
                },
                {
                    "name": "Sugar",
                    "quantity": "2",
                    "unit": "tsp (approx.)",
                    "uncertain": True,
                    "original_phrase": "andaaz se sugar, maybe two spoons",
                    "note": "Uncertain spoon size — confirm sweetness preference.",
                },
                {
                    "name": "Whole milk",
                    "quantity": "1",
                    "unit": "cup",
                    "uncertain": False,
                    "original_phrase": "one cup of milk",
                    "note": "",
                },
            ],
            "steps": [
                "Bring 1 cup of water to a boil in a saucepan.",
                "Add crushed ginger, crushed cardamom pods, tea leaves, and sugar.",
                "Simmer for 2 minutes so the tea and spices infuse.",
                "Pour in 1 cup of milk and bring to a rolling boil, lowering heat to prevent spillover.",
                "Simmer for 3–4 minutes until the chai turns a rich caramel colour, then strain into cups.",
            ],
            "tips": [
                "Simmer slightly longer for a thicker, kadak style tea.",
            ],
            "unclear_steps": [
                "Exact heat level (medium vs. low) after adding milk was not stated in the audio — watch closely for spillover.",
                "Sugar spoon size ('andaaz se sugar, maybe two spoons') unspecified — heaped vs. level tsp.",
                "Optional steeping rest time after turning off the flame was not mentioned.",
            ],
            "source_notes": "Transcribed directly 'as filmed' — authentic andaaz phrases preserved without guessing.",
        }
    else:
        recipe = {
            "title": "Home-Style Dal Tadka",
            "description": (
                "Everyday comfort yellow lentils pressure-cooked with turmeric and finished "
                "with a sizzling ghee, cumin, and garlic tempering."
            ),
            "servings": "3–4 servings",
            "prep_time": "10 mins",
            "cook_time": "25 mins",
            "ingredients": [
                {
                    "name": "Toor dal (split pigeon peas)",
                    "quantity": "1",
                    "unit": "katori (~150 g)",
                    "uncertain": True,
                    "original_phrase": "one steel katori of toor dal",
                    "note": "Home bowl size varies; ~150 g is a medium steel katori.",
                },
                {
                    "name": "Water",
                    "quantity": "3",
                    "unit": "katoris (~450 ml)",
                    "uncertain": True,
                    "original_phrase": "three katoris of water",
                    "note": "Use the same katori used to measure the dal.",
                },
                {
                    "name": "Turmeric powder (haldi)",
                    "quantity": "1/2",
                    "unit": "tsp",
                    "uncertain": False,
                    "original_phrase": "half a spoon of haldi",
                    "note": "",
                },
                {
                    "name": "Salt (namak)",
                    "quantity": "1",
                    "unit": "tsp (to taste)",
                    "uncertain": True,
                    "original_phrase": "namak swaad anusaar",
                    "note": "Spoken 'to taste' — confirm exact spoon measurement.",
                },
                {
                    "name": "Ghee",
                    "quantity": "1.5",
                    "unit": "tbsp",
                    "uncertain": True,
                    "original_phrase": "a generous spoon of ghee",
                    "note": "Estimated from 'generous spoon'.",
                },
                {
                    "name": "Cumin seeds (jeera)",
                    "quantity": "1",
                    "unit": "tsp",
                    "uncertain": False,
                    "original_phrase": "jeera",
                    "note": "",
                },
                {
                    "name": "Asafoetida (hing)",
                    "quantity": "1",
                    "unit": "pinch",
                    "uncertain": True,
                    "original_phrase": "a pinch of hing",
                    "note": "Strength depends on brand; start with a small pinch.",
                },
                {
                    "name": "Garlic cloves, finely chopped",
                    "quantity": "4",
                    "unit": "cloves",
                    "uncertain": True,
                    "original_phrase": "chopped garlic",
                    "note": "Exact clove count not specified in audio.",
                },
                {
                    "name": "Dried whole red chillies",
                    "quantity": "2",
                    "unit": "whole",
                    "uncertain": False,
                    "original_phrase": "two dried red chillies",
                    "note": "",
                },
                {
                    "name": "Fresh coriander leaves (dhaniya), chopped",
                    "quantity": "1",
                    "unit": "handful (~1/4 cup)",
                    "uncertain": True,
                    "original_phrase": "a mutthi of fresh dhaniya",
                    "note": "'Mutthi' (handful) estimated at ~1/4 cup chopped.",
                },
            ],
            "steps": [
                "Rinse the toor dal 2–3 times in water until mostly clear.",
                "Add dal, water, turmeric, and salt to a pressure cooker and cook for 3 whistles.",
                "Let the pressure release naturally, then lightly whisk the dal for a creamy texture.",
                "In a small tadka pan, heat ghee over medium heat and add cumin seeds until they crackle.",
                "Add hing, chopped garlic, and dried red chillies; sauté until garlic turns golden.",
                "Pour the hot tadka over the dal, garnish with fresh coriander, and serve warm.",
            ],
            "tips": [
                "Add a splash of hot water after cooking if the dal thickens on standing.",
            ],
            "unclear_steps": [
                "Flame setting (medium vs. high) for the 3 pressure-cooker whistles was not specified.",
                "Exact garlic clove count and cut size (minced vs. sliced) were omitted in the clip.",
                "Tadka pan ghee temperature cue (shimmering vs. smoking) was not explicitly stated — keep heat medium so spices don't burn.",
            ],
            "source_notes": "Transcribed directly 'as filmed' — authentic andaaz phrases preserved (katori, pinch, mutthi) without guessing.",
        }

    # Fold visual notes into the mock recipe so the user sees visual inputs reflected.
    if note_text:
        recipe["tips"].append(f"Visual note included: {note_text}")
    if image_names:
        recipe["tips"].append(
            f"Reference photo(s) attached ({len(image_names)}): {', '.join(image_names)}"
        )

    return recipe


def save_recipe(recipe: dict, source_info: dict | None = None) -> dict:
    """Mock saving a finalized recipe and returning a saved reference.

    Contract:
        save_recipe(recipe, source_info) -> saved reference (dict or str)
    """
    time.sleep(0.25)

    if not recipe or not recipe.get("title"):
        raise ValueError("Cannot save an empty recipe without a title.")

    recipe_id = f"andaaz-{uuid.uuid4().hex[:8]}"
    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

    return {
        "reference_id": recipe_id,
        "saved_at": timestamp,
        "storage": "mock-local-memory",
        "title": recipe.get("title"),
        "source_summary": (source_info or {}).get("audio_filename", "manual/demo"),
        "message": f"Saved '{recipe.get('title')}' with reference ID {recipe_id}.",
    }


def ask_cooking_assistant(
    question: str,
    recipe: dict,
    preferences: dict | None = None,
) -> str:
    """Mock mid-cook 'What if?' / troubleshooting assistant."""
    return recipe_utils.answer_troubleshoot_question(question, recipe, preferences)
