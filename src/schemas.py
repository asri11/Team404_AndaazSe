from typing import List, Optional
from pydantic import BaseModel, Field, field_validator


class IngredientItem(BaseModel):
    name: str = Field(..., min_length=1, description="Ingredient name")
    quantity: str = Field(
        ...,
        min_length=1,
        description="Exact spoken or visual quantity, keeping authentic 'andaaz' terms like '1 pinch', '1 katori', or 'swadanusar'",
    )
    notes: Optional[str] = Field(
        default=None,
        description="Preparation notes such as 'finely chopped' or 'roasted'",
    )
    is_estimated: bool = Field(
        default=False,
        description="True only if quantity was inferred rather than explicitly stated",
    )


class CookingStep(BaseModel):
    step_number: int = Field(..., ge=1, description="Sequential step number starting at 1")
    instruction: str = Field(..., min_length=1, description="Clear actionable cooking instruction")
    duration_minutes: Optional[int] = Field(
        default=None,
        ge=0,
        description="Estimated timer in minutes if mentioned or implied by cooking cue",
    )
    visual_cue: Optional[str] = Field(
        default=None,
        description="Sensory cue to watch for (e.g., 'until onions turn translucent', 'oil separates')",
    )


class IngredientSwap(BaseModel):
    original_ingredient: str = Field(..., description="Ingredient from Layer 1 original recipe")
    replacement_ingredient: str = Field(..., description="Personalized replacement ingredient and quantity")
    reason: str = Field(
        ...,
        description="Why this swap was made (e.g., 'Dairy allergy', 'Lower spice preference', 'Scaled to 4 servings')",
    )


class OriginalRecipe(BaseModel):
    """Layer 1: Honest 'As Filmed' recipe preserving authentic andaaz measurements."""
    title: str = Field(..., min_length=1, description="Dish name")
    servings: str = Field(default="Not specified", description="Original yield as stated in video, or 'Not specified'")
    ingredients: List[IngredientItem] = Field(..., description="Exact ingredients from the creator's video")
    steps: List[CookingStep] = Field(..., description="Chronological cooking instructions as demonstrated")
    missing_or_unclear_details: List[str] = Field(
        default_factory=list,
        description="Honest flags where quantities, temperatures, or steps were skipped or unclear in the video",
    )


class AdaptedRecipe(BaseModel):
    """Layer 2: 'My Touch' recipe tailored to the user's allergies, taste, diet, and servings."""
    adapted_title: str = Field(..., min_length=1, description="Personalized recipe title")
    target_servings: str = Field(..., description="Adjusted serving size")
    ingredients: List[IngredientItem] = Field(..., description="Updated ingredient list after swaps and scaling")
    steps: List[CookingStep] = Field(..., description="Updated cooking steps reflecting swaps and adjustments")
    changes_made: List[IngredientSwap] = Field(
        default_factory=list,
        description="Explicit log of every substitution or adjustment made from Layer 1",
    )
    chef_tip: str = Field(
        ...,
        description="Practical tip to keep the dish authentic despite the custom modifications",
    )


class UserPreferences(BaseModel):
    allergies: List[str] = Field(default_factory=list, description="Allergens to strictly exclude")
    dietary_tags: List[str] = Field(
        default_factory=list,
        description="Dietary preferences such as 'Vegetarian', 'Vegan', 'Gluten-Free', 'Low-Oil'",
    )
    spice_level: str = Field(default="Medium", description="Mild, Medium, Spicy, or Original")
    target_servings: int = Field(default=2, ge=1, le=20, description="Desired number of servings")
    pantry_notes: Optional[str] = Field(
        default=None,
        description="Optional extra requests (e.g., 'no cream available, use milk', 'less salty')",
    )

    @field_validator("allergies", "dietary_tags", mode="before")
    @classmethod
    def _clean_string_list(cls, value):
        if not value:
            return []
        return [item.strip() for item in value if isinstance(item, str) and item.strip()]


class RecipeResponse(BaseModel):
    title: str = Field(..., min_length=1, description="Top-level dish title for storage & UI display")
    dish_summary: str = Field(..., description="Brief 1-2 sentence overview of the dish")
    original_recipe: OriginalRecipe = Field(..., description="Layer 1: Honest As-Filmed Recipe")
    my_touch_recipe: AdaptedRecipe = Field(..., description="Layer 2: Personalized My-Touch Recipe")

    def to_storage_dict(self) -> dict:
        """
        Formats output so it is 100% compatible with recipe_storage.py
        (exposing top-level title, ingredients, steps alongside both layers).
        """
        data = self.model_dump()
        data["ingredients"] = [i.model_dump() for i in self.my_touch_recipe.ingredients]
        data["steps"] = [s.model_dump() for s in self.my_touch_recipe.steps]
        return data