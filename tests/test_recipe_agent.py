"""Tests for src.recipe_agent and src.schemas."""

import os
from types import SimpleNamespace
import pytest
from pydantic import ValidationError

import src.recipe_agent as recipe_agent
from recipe_storage import validate_recipe
from src.recipe_agent import (
    ADAPT_SYSTEM_PROMPT,
    COOK_ALONG_SYSTEM_PROMPT,
    RECIPE_SYSTEM_PROMPT,
    _build_bedrock_model,
    _build_boto_session,
    adapt_recipe,
    ask_cooking_assistant,
    generate_recipe,
)
from src.schemas import AdaptedRecipe, RecipeResponse, UserPreferences


SAMPLE_TRANSCRIPT = (
    "Heat 2 tbsp oil, add 1 tsp jeera, sauté 2 medium onions until light golden, "
    "then add 200 g crumbled paneer and salt swadanusar."
)


def test_user_preferences_cleans_lists_and_validates_servings():
    prefs = UserPreferences(
        allergies=[" Dairy ", "", "  Peanuts  "],
        dietary_tags=["  ", "Gluten-Free"],
        target_servings=4,
    )
    assert prefs.allergies == ["Dairy", "Peanuts"]
    assert prefs.dietary_tags == ["Gluten-Free"]

    with pytest.raises(ValidationError):
        UserPreferences(target_servings=0)

    with pytest.raises(ValidationError):
        UserPreferences(target_servings=25)


def test_generate_recipe_rejects_short_transcript():
    with pytest.raises(ValueError, match="too short"):
        generate_recipe("   short   ")


def test_generate_recipe_mock_default_and_storage_compatibility(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "mock")

    result = generate_recipe(SAMPLE_TRANSCRIPT)
    assert isinstance(result, RecipeResponse)
    assert result.title == "Homestyle Paneer Bhurji"
    assert len(result.original_recipe.ingredients) == 5
    assert result.my_touch_recipe.changes_made == []

    storage_dict = result.to_storage_dict()
    assert storage_dict["title"] == result.title
    assert len(storage_dict["ingredients"]) == len(result.my_touch_recipe.ingredients)
    assert len(storage_dict["steps"]) == len(result.my_touch_recipe.steps)

    # Mock recipe uses "swadanusar", so validate_recipe should surface only a vague-quantity warning (no errors).
    warnings = validate_recipe(storage_dict)
    assert all(w["severity"] != "error" for w in warnings)


def test_generate_recipe_mock_applies_dairy_swap_and_scaling(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "mock")
    prefs = UserPreferences(allergies=["Dairy"], target_servings=4)

    result = generate_recipe(SAMPLE_TRANSCRIPT, prefs)
    assert result.my_touch_recipe.adapted_title == "My Touch: Dairy-Free Tofu Bhurji"
    assert result.my_touch_recipe.target_servings == "4 servings"
    assert any(i.name == "Firm Tofu (pressed)" and i.quantity == "400 g" for i in result.my_touch_recipe.ingredients)
    assert all("paneer" not in s.instruction.lower() for s in result.my_touch_recipe.steps)
    assert len(result.my_touch_recipe.changes_made) == 1
    assert result.my_touch_recipe.changes_made[0].original_ingredient == "200 g Paneer"


def test_generate_recipe_bedrock_mode_invokes_strands_agent(monkeypatch):
    # Build a valid RecipeResponse fixture via mock mode first.
    monkeypatch.setenv("LLM_PROVIDER", "mock")
    expected_response = generate_recipe(SAMPLE_TRANSCRIPT)
    monkeypatch.setenv("LLM_PROVIDER", "bedrock")

    captured = {}

    class FakeAgent:
        def __init__(self, model, system_prompt):
            captured["model"] = model
            captured["system_prompt"] = system_prompt

        def __call__(self, user_prompt, structured_output_model):
            captured["user_prompt"] = user_prompt
            captured["structured_output_model"] = structured_output_model
            return SimpleNamespace(structured_output=expected_response)

    monkeypatch.setattr(recipe_agent, "_build_bedrock_model", lambda: "fake-bedrock-model")
    monkeypatch.setattr(recipe_agent, "Agent", FakeAgent)

    prefs = UserPreferences(
        allergies=["Nuts"],
        dietary_tags=["High-Protein"],
        spice_level="Spicy",
        target_servings=3,
        pantry_notes="no garam masala available",
    )
    result = generate_recipe(SAMPLE_TRANSCRIPT, prefs)

    assert result is expected_response
    assert captured["model"] == "fake-bedrock-model"
    assert captured["system_prompt"] == RECIPE_SYSTEM_PROMPT
    assert captured["structured_output_model"] is RecipeResponse
    assert "Nuts" in captured["user_prompt"]
    assert "High-Protein" in captured["user_prompt"]
    assert "Spicy" in captured["user_prompt"]
    assert "3" in captured["user_prompt"]
    assert "no garam masala available" in captured["user_prompt"]


def test_ask_cooking_assistant_validation_and_layers(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "mock")
    recipe = generate_recipe(SAMPLE_TRANSCRIPT, UserPreferences(allergies=["Dairy"]))

    with pytest.raises(ValueError, match="cannot be empty"):
        ask_cooking_assistant("   ", recipe)

    with pytest.raises(ValueError, match="active_layer"):
        ask_cooking_assistant("Is it done?", recipe, active_layer="invalid")

    mock_answer = ask_cooking_assistant("Too watery, what do I do?", recipe)
    assert "Homestyle Paneer Bhurji" in mock_answer

    monkeypatch.setenv("LLM_PROVIDER", "bedrock")
    captured = {}

    class FakeAssistant:
        def __init__(self, model, system_prompt):
            captured["model"] = model
            captured["system_prompt"] = system_prompt

        def __call__(self, prompt):
            captured["prompt"] = prompt
            return "Simmer uncovered for 2 minutes."

    monkeypatch.setattr(recipe_agent, "_build_bedrock_model", lambda: "fake-bedrock-model")
    monkeypatch.setattr(recipe_agent, "Agent", FakeAssistant)

    answer = ask_cooking_assistant("Can I skip resting?", recipe, active_layer="original")
    assert answer == "Simmer uncovered for 2 minutes."
    assert captured["system_prompt"] == COOK_ALONG_SYSTEM_PROMPT
    assert "Active Recipe (original):" in captured["prompt"]
    assert "Paneer" in captured["prompt"]


def test_env_fallback_ignores_blank_strings(monkeypatch):
    monkeypatch.setenv("AWS_REGION", "   ")
    monkeypatch.setenv("BEDROCK_MODEL_ID", "")
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "")
    monkeypatch.setenv("AWS_PROFILE", "")

    session_calls = []

    def fake_session(**kwargs):
        session_calls.append(kwargs)
        return SimpleNamespace(region_name=kwargs.get("region_name"))

    class FakeBedrockModel:
        def __init__(self, model_id, boto_session, temperature, max_tokens, streaming):
            self.model_id = model_id
            self.boto_session = boto_session
            self.temperature = temperature
            self.max_tokens = max_tokens
            self.streaming = streaming

    monkeypatch.setattr(recipe_agent.boto3, "Session", fake_session)
    monkeypatch.setattr(recipe_agent, "BedrockModel", FakeBedrockModel)

    model = _build_bedrock_model()
    assert model.model_id == "apac.amazon.nova-pro-v1:0"
    assert model.max_tokens == 3000
    assert model.streaming is False
    assert session_calls[-1] == {"region_name": "ap-south-1"}

    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "AKIATEST")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "secret")
    monkeypatch.setenv("AWS_BEARER_TOKEN_BEDROCK", "   ")
    _build_boto_session()
    assert "AWS_BEARER_TOKEN_BEDROCK" not in os.environ
    assert session_calls[-1]["aws_access_key_id"] == "AKIATEST"
    assert session_calls[-1]["aws_secret_access_key"] == "secret"
    assert session_calls[-1]["region_name"] == "ap-south-1"


def test_adapt_recipe_bedrock_mode_passes_adapted_schema(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "mock")
    base_resp = generate_recipe(SAMPLE_TRANSCRIPT)
    monkeypatch.setenv("LLM_PROVIDER", "bedrock")

    captured = {}

    class FakeAgent:
        def __init__(self, model, system_prompt):
            captured["model"] = model
            captured["system_prompt"] = system_prompt

        def __call__(self, user_prompt, structured_output_model):
            captured["user_prompt"] = user_prompt
            captured["structured_output_model"] = structured_output_model
            return SimpleNamespace(structured_output=base_resp.my_touch_recipe)

    monkeypatch.setattr(recipe_agent, "_build_bedrock_model", lambda: "fake-bedrock-model")
    monkeypatch.setattr(recipe_agent, "Agent", FakeAgent)

    prefs = UserPreferences(dietary_tags=["Vegan"], target_servings=4)
    adapted = adapt_recipe(base_resp, prefs)

    assert isinstance(adapted, AdaptedRecipe)
    assert captured["system_prompt"] == ADAPT_SYSTEM_PROMPT
    assert captured["structured_output_model"] is AdaptedRecipe
    assert "Vegan" in captured["user_prompt"]
    assert "4" in captured["user_prompt"]
