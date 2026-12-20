import os
from typing import Optional
import boto3
from dotenv import load_dotenv
from strands import Agent
from strands.models import BedrockModel

from src.schemas import (
    AdaptedRecipe,
    CookingStep,
    IngredientItem,
    IngredientSwap,
    OriginalRecipe,
    RecipeResponse,
    UserPreferences,
)

load_dotenv()


def _env_or_default(name: str, default: str = "") -> str:
    """Return stripped env var value or fallback default when unset/blank."""
    return (os.getenv(name) or "").strip() or default


def _build_boto_session() -> boto3.Session:
    """
    Creates a boto3 Session using explicit AWS_ACCESS_KEY_ID/SECRET if set in .env,
    otherwise falls back to AWS_PROFILE (e.g., 'andaazse') or default credentials.
    """
    # Empty AWS_BEARER_TOKEN_BEDROCK="" in .env causes botocore to skip SigV4 and fail.
    if not _env_or_default("AWS_BEARER_TOKEN_BEDROCK"):
        os.environ.pop("AWS_BEARER_TOKEN_BEDROCK", None)

    region_name = _env_or_default("AWS_REGION", "ap-south-1")
    access_key = _env_or_default("AWS_ACCESS_KEY_ID")
    secret_key = _env_or_default("AWS_SECRET_ACCESS_KEY")
    session_token = _env_or_default("AWS_SESSION_TOKEN")

    if access_key and secret_key:
        return boto3.Session(
            aws_access_key_id=access_key,
            aws_secret_access_key=secret_key,
            aws_session_token=session_token or None,
            region_name=region_name,
        )

    profile_name = _env_or_default("AWS_PROFILE")
    if profile_name:
        return boto3.Session(profile_name=profile_name, region_name=region_name)

    return boto3.Session(region_name=region_name)


def _build_bedrock_model(model_id_override: Optional[str] = None) -> BedrockModel:
    """Initializes BedrockModel for Amazon Bedrock (non-streaming to avoid ToolUse stream errors)."""
    model_id = model_id_override or _env_or_default("BEDROCK_MODEL_ID", "apac.amazon.nova-pro-v1:0")
    max_tokens = int(_env_or_default("BEDROCK_MAX_TOKENS", "3000"))
    session = _build_boto_session()
    return BedrockModel(
        model_id=model_id,
        boto_session=session,
        temperature=0.2,
        max_tokens=max_tokens,
        streaming=False,
    )


def _invoke_structured_agent(user_prompt: str, system_prompt: str, output_model: type):
    """Run Strands structured output with automatic Nova Pro fallback on ToolUse stream errors."""
    model = _build_bedrock_model()
    agent = Agent(model=model, system_prompt=system_prompt)
    try:
        return agent(user_prompt, structured_output_model=output_model).structured_output
    except Exception as exc:
        err_text = str(exc)
        current_id = _env_or_default("BEDROCK_MODEL_ID", "apac.amazon.nova-pro-v1:0")
        if ("ToolUse" in err_text or "modelStreamErrorException" in err_text) and "nova-lite" in current_id:
            fallback_model = _build_bedrock_model(model_id_override="apac.amazon.nova-pro-v1:0")
            fallback_agent = Agent(model=fallback_model, system_prompt=system_prompt)
            return fallback_agent(user_prompt, structured_output_model=output_model).structured_output
        raise


RECIPE_SYSTEM_PROMPT = """
You are the culinary AI engine for 'Andaaz Se', an app that converts home-cooking videos into structured, trustworthy recipes.

You MUST produce two distinct layers in your structured output:

1. LAYER 1 — HONEST ORIGINAL RECIPE ('original_recipe'):
   - Capture ONLY what the creator actually said or demonstrated.
   - Preserve authentic Indian/home-cooking 'andaaz' measurements (e.g., '1 pinch', '1 katori', '2 fistfuls', 'swadanusar') instead of inventing fake gram weights.
   - Never hallucinate missing ingredients or hidden steps. If salt quantity, cooking time, or flame level was not stated, list it explicitly under 'missing_or_unclear_details'.

2. LAYER 2 — 'MY TOUCH' PERSONALIZED RECIPE ('my_touch_recipe'):
   - Strictly enforce safety first: completely remove every allergen listed in 'allergies' from both ingredients and cooking steps, replacing them with safe culinary substitutes.
   - Apply all dietary tags (e.g., Vegan, Gluten-Free, Low-Oil), desired spice level, target servings, and pantry notes.
   - Scale ingredient quantities cleanly to match 'target_servings'.
   - Record every substitution or major adjustment in 'changes_made' so the user sees exactly what changed from Layer 1.
""".strip()


COOK_ALONG_SYSTEM_PROMPT = """
You are a real-time kitchen companion helping a home cook follow their Andaaz Se recipe step by step.
Answer concise, practical mid-cook questions (troubleshooting consistency, fixing over-salting/spice, timing cues, quick swaps, or scaling) based strictly on the provided recipe context. Keep answers clear, encouraging, and directly actionable while their stove is on.
""".strip()


ADAPT_SYSTEM_PROMPT = """
You are adapting an authentic Layer 1 home-cooking recipe into a personalized Layer 2 ('My Touch') recipe.
Rules:
- If 'Vegan' is requested: remove ALL meat, poultry, seafood, eggs, honey, and ALL dairy (ghee, butter, makkhan, cream, malai, dahi/curd/yogurt, paneer, milk, khoya/mawa, cheese) from BOTH ingredients and steps, replacing each with authentic Indian plant-based alternatives (e.g., soya chunks / extra-firm tofu / jackfruit, coconut or cashew cream, soy/coconut yogurt, vegan butter or oil).
- If 'Vegetarian' is requested: remove ALL meat, poultry, seafood, and eggs (e.g., paneer, soya chunks, or jackfruit).
- Strictly eliminate all listed allergens from both ingredients and steps.
- Scale ingredient quantities cleanly to match 'target_servings' and adjust spice/oil/salt/pantry notes.
- Update 'adapted_title' when the main protein changes, and record every substitution in 'changes_made'.
""".strip()


def _mock_generate_recipe(transcript: str, prefs: UserPreferences) -> RecipeResponse:
    """Deterministic offline generator used only when LLM_PROVIDER=mock."""
    allergies_lower = [a.lower() for a in prefs.allergies]
    is_vegan = any(t.lower() == "vegan" for t in prefs.dietary_tags)
    needs_dairy_swap = "dairy" in allergies_lower or "paneer" in allergies_lower or is_vegan

    orig_ingredients = [
        IngredientItem(name="Oil", quantity="2 tbsp", is_estimated=False),
        IngredientItem(name="Jeera (cumin seeds)", quantity="1 tsp", is_estimated=False),
        IngredientItem(name="Onion", quantity="2 medium", notes="finely chopped", is_estimated=False),
        IngredientItem(name="Paneer", quantity="200 g", notes="crumbled", is_estimated=False),
        IngredientItem(name="Salt", quantity="swadanusar (to taste)", is_estimated=False),
    ]
    orig_steps = [
        CookingStep(step_number=1, instruction="Heat oil and crackle jeera.", duration_minutes=1, visual_cue="seeds splutter"),
        CookingStep(step_number=2, instruction="Sauté onions until light golden.", duration_minutes=4, visual_cue="light golden edges"),
        CookingStep(step_number=3, instruction="Add crumbled paneer and salt, mix gently.", duration_minutes=2, visual_cue="heated through"),
    ]

    adapted_ingredients = []
    changes = []
    scale_factor = prefs.target_servings / 2.0

    for item in orig_ingredients:
        if needs_dairy_swap and item.name.lower() == "paneer":
            scaled_qty = f"{int(200 * scale_factor)} g"
            adapted_ingredients.append(
                IngredientItem(name="Firm Tofu (pressed)", quantity=scaled_qty, notes="crumbled", is_estimated=True)
            )
            changes.append(
                IngredientSwap(
                    original_ingredient="200 g Paneer",
                    replacement_ingredient=f"{scaled_qty} Firm Tofu (pressed)",
                    reason="Dairy allergy / Vegan preference",
                )
            )
        else:
            adapted_ingredients.append(item.model_copy())

    adapted_steps = [
        CookingStep(
            step_number=s.step_number,
            instruction=s.instruction.replace("paneer", "crumbled firm tofu") if needs_dairy_swap else s.instruction,
            duration_minutes=s.duration_minutes,
            visual_cue=s.visual_cue,
        )
        for s in orig_steps
    ]

    return RecipeResponse(
        title="Homestyle Paneer Bhurji",
        dish_summary="Quick spiced scrambled cottage cheese sautéed with onions and aromatic spices.",
        original_recipe=OriginalRecipe(
            title="Homestyle Paneer Bhurji",
            servings="2 servings",
            ingredients=orig_ingredients,
            steps=orig_steps,
            missing_or_unclear_details=["Exact flame level not stated", "Exact salt measurement left to andaaz"],
        ),
        my_touch_recipe=AdaptedRecipe(
            adapted_title="My Touch: Dairy-Free Tofu Bhurji" if needs_dairy_swap else "My Touch: Homestyle Paneer Bhurji",
            target_servings=f"{prefs.target_servings} servings",
            ingredients=adapted_ingredients,
            steps=adapted_steps,
            changes_made=changes,
            chef_tip="Press tofu for 10 minutes before crumbling so it absorbs the masala without releasing excess water.",
        ),
    )


def generate_recipe(
    transcript: str,
    preferences: Optional[UserPreferences] = None,
) -> RecipeResponse:
    """
    Generates Layer 1 (Original) and Layer 2 ('My Touch') structured recipes from a cooking transcript.
    """
    cleaned = (transcript or "").strip()
    if len(cleaned) < 15:
        raise ValueError("Transcript is empty or too short to extract a valid recipe.")

    prefs = preferences or UserPreferences()

    if _env_or_default("LLM_PROVIDER", "bedrock").lower() == "mock":
        return _mock_generate_recipe(cleaned, prefs)

    user_prompt = f"""
Analyze the following cooking video transcript and generate both Layer 1 (Original Recipe) and Layer 2 (My Touch Adapted Recipe).

--- COOKING TRANSCRIPT ---
{cleaned}

--- USER 'MY TOUCH' PREFERENCES ---
- Allergies to strictly exclude: {', '.join(prefs.allergies) if prefs.allergies else 'None'}
- Dietary preferences: {', '.join(prefs.dietary_tags) if prefs.dietary_tags else 'None'}
- Desired spice level: {prefs.spice_level}
- Target servings: {prefs.target_servings}
- Pantry / custom notes: {prefs.pantry_notes or 'None'}
""".strip()

    return _invoke_structured_agent(user_prompt, RECIPE_SYSTEM_PROMPT, RecipeResponse)


def adapt_recipe(
    recipe_context: RecipeResponse | OriginalRecipe,
    preferences: Optional[UserPreferences] = None,
) -> AdaptedRecipe:
    """
    Adapts a Layer 1 OriginalRecipe into a Layer 2 ('My Touch') AdaptedRecipe
    applying dietary rules (e.g., Vegan, Vegetarian), allergies, spice/scaling, and pantry notes.
    """
    original = (
        recipe_context.original_recipe
        if isinstance(recipe_context, RecipeResponse)
        else recipe_context
    )
    prefs = preferences or UserPreferences()

    if _env_or_default("LLM_PROVIDER", "bedrock").lower() == "mock":
        return _mock_generate_recipe(original.title, prefs).my_touch_recipe

    user_prompt = f"""
Adapt this Layer 1 Original Recipe into a Layer 2 'My Touch' recipe.

--- LAYER 1 ORIGINAL RECIPE ---
{original.model_dump_json(indent=2)}

--- USER 'MY TOUCH' PREFERENCES ---
- Allergies to strictly exclude: {', '.join(prefs.allergies) if prefs.allergies else 'None'}
- Dietary preferences: {', '.join(prefs.dietary_tags) if prefs.dietary_tags else 'None'}
- Desired spice level: {prefs.spice_level}
- Target servings: {prefs.target_servings}
- Pantry / custom notes: {prefs.pantry_notes or 'None'}
""".strip()

    return _invoke_structured_agent(user_prompt, ADAPT_SYSTEM_PROMPT, AdaptedRecipe)


def ask_cooking_assistant(
    question: str,
    recipe_context: RecipeResponse,
    active_layer: str = "my_touch",
) -> str:
    """
    Handles interactive Cook-Along follow-through Q&A mid-cook.
    """
    cleaned_q = (question or "").strip()
    if not cleaned_q:
        raise ValueError("Cooking question cannot be empty.")

    layer = (active_layer or "my_touch").strip().lower()
    if layer not in {"my_touch", "original"}:
        raise ValueError("active_layer must be 'my_touch' or 'original'.")

    if _env_or_default("LLM_PROVIDER", "bedrock").lower() == "mock":
        return f"Based on your {layer} recipe ({recipe_context.title}), simmer uncovered on medium heat for 2-3 minutes to reduce excess moisture."

    model = _build_bedrock_model()
    assistant = Agent(
        model=model,
        system_prompt=COOK_ALONG_SYSTEM_PROMPT,
    )

    chosen_recipe = (
        recipe_context.my_touch_recipe.model_dump_json(indent=2)
        if layer == "my_touch"
        else recipe_context.original_recipe.model_dump_json(indent=2)
    )

    prompt = f"""
Active Recipe ({layer}):
{chosen_recipe}

Cook's Question:
{cleaned_q}
""".strip()

    response = assistant(prompt)
    return str(response)