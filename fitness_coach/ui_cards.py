"""Typed Generative UI card payloads for React Native Coach chat.

Tools emit these validated Pydantic models under `ui_card` in their JSON
responses so the Expo mobile app renders crisp, adaptive native cards inline
without asking the LLM to hand-format HTML or JSON in prose.
"""

from __future__ import annotations

from typing import Annotated, Literal, Union

from pydantic import BaseModel, ConfigDict, Field

from fitness_coach.models import MealEntry, WorkoutSession
from fitness_coach.services.nutrition_math import DailySummary


class MealOptionItem(BaseModel):
    """One selectable meal option inside a MealOptionsCard."""

    model_config = ConfigDict(extra="forbid")

    name: str
    serving_description: str
    calories: float = Field(..., ge=0.0)
    protein_g: float = Field(..., ge=0.0)
    carbs_g: float = Field(..., ge=0.0)
    fat_g: float = Field(..., ge=0.0)
    source: Literal["staple", "usda", "manual"]
    staple_id: str | None = None
    verified: bool = True


class MealLoggedCard(BaseModel):
    """Confirms a logged meal with deterministic remaining budget and Undo."""

    model_config = ConfigDict(extra="forbid")

    type: Literal["meal_logged"] = "meal_logged"
    meal: MealEntry
    summary: DailySummary
    can_undo: bool = True


class MealOptionsCard(BaseModel):
    """Interactive option picker rendered inline when a food query is ambiguous."""

    model_config = ConfigDict(extra="forbid")

    type: Literal["meal_options"] = "meal_options"
    title: str
    query: str
    options: list[MealOptionItem]


class PhotoItemBreakdown(BaseModel):
    """One identified food item inside a PhotoConfirmCard."""

    model_config = ConfigDict(extra="forbid")

    name: str
    calories: float = Field(..., ge=0.0)
    protein_g: float = Field(..., ge=0.0)
    carbs_g: float = Field(..., ge=0.0)
    fat_g: float = Field(..., ge=0.0)
    source: Literal["staple", "usda", "manual"] = "usda"


class PhotoConfirmCard(BaseModel):
    """Hybrid Confirmation card for meal photos: tweak portion, Log Meal, or Just Strategize."""

    model_config = ConfigDict(extra="forbid")

    type: Literal["photo_confirm"] = "photo_confirm"
    name: str
    items: list[PhotoItemBreakdown]
    calories: float = Field(..., ge=0.0)
    protein_g: float = Field(..., ge=0.0)
    carbs_g: float = Field(..., ge=0.0)
    fat_g: float = Field(..., ge=0.0)
    scale_options: list[float] = Field(default_factory=lambda: [0.75, 1.0, 1.25])
    notes: str | None = None


class WorkoutLoggedCard(BaseModel):
    """Confirms a logged Life Time strength session with Undo."""

    model_config = ConfigDict(extra="forbid")

    type: Literal["workout_logged"] = "workout_logged"
    workout: WorkoutSession
    can_undo: bool = True


class MacroSnapshotCard(BaseModel):
    """Live deterministic daily budget snapshot card."""

    model_config = ConfigDict(extra="forbid")

    type: Literal["macro_snapshot"] = "macro_snapshot"
    summary: DailySummary


UICard = Annotated[
    Union[
        MealLoggedCard,
        MealOptionsCard,
        PhotoConfirmCard,
        WorkoutLoggedCard,
        MacroSnapshotCard,
    ],
    Field(discriminator="type"),
]
