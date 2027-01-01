"""Pydantic v2 domain models for Firestore persistence (Layer 1 — zero ADK imports).

Collections (isolated in the `ct-fitness-coach` Firestore database):
    daily_logs/{YYYY-MM-DD}              -> DailyLog
    workouts/{YYYY-MM-DD}_{short_id}     -> WorkoutSession
    staples/{slug}                       -> StapleItem
"""

from __future__ import annotations

import re
from datetime import date as date_cls
from datetime import datetime, timezone
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

_ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9_-]*$")


def utc_now_iso() -> str:
    """Returns the current UTC timestamp in ISO-8601 format."""
    return datetime.now(timezone.utc).isoformat()


def _validate_iso_date(value: str) -> str:
    if not _ISO_DATE_RE.match(value):
        raise ValueError("date must be formatted as YYYY-MM-DD")
    date_cls.fromisoformat(value)
    return value


class MacroTotals(BaseModel):
    """Deterministic macronutrient totals (rounded to 1 decimal place)."""

    model_config = ConfigDict(extra="forbid")

    calories: float = Field(default=0.0, ge=0.0)
    protein_g: float = Field(default=0.0, ge=0.0)
    carbs_g: float = Field(default=0.0, ge=0.0)
    fat_g: float = Field(default=0.0, ge=0.0)

    @field_validator("calories", "protein_g", "carbs_g", "fat_g")
    @classmethod
    def _round_macro(cls, value: float) -> float:
        return round(float(value), 1)


class MealComponent(BaseModel):
    """An individual ingredient inside a composite MealEntry or StapleItem."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(..., min_length=1)
    quantity: float = Field(default=1.0, gt=0.0)
    unit: str = Field(default="serving", min_length=1)
    calories: float = Field(..., ge=0.0)
    protein_g: float = Field(..., ge=0.0)
    carbs_g: float = Field(..., ge=0.0)
    fat_g: float = Field(..., ge=0.0)
    source: Literal["staple", "usda", "manual"] = "manual"
    staple_id: str | None = None

    @field_validator("quantity")
    @classmethod
    def _round_quantity(cls, value: float) -> float:
        return round(float(value), 2)

    @field_validator("calories", "protein_g", "carbs_g", "fat_g")
    @classmethod
    def _round_macro(cls, value: float) -> float:
        return round(float(value), 1)


class MealEntry(BaseModel):
    """A single logged meal or drink inside a DailyLog (flat or composite)."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(..., min_length=1)
    name: str = Field(..., min_length=1)
    calories: float = Field(default=0.0, ge=0.0)
    protein_g: float = Field(default=0.0, ge=0.0)
    carbs_g: float = Field(default=0.0, ge=0.0)
    fat_g: float = Field(default=0.0, ge=0.0)
    source: Literal["staple", "usda", "manual"] = "manual"
    staple_id: str | None = None
    components: list[MealComponent] = Field(default_factory=list)
    logged_at: str = Field(default_factory=utc_now_iso)
    notes: str | None = None

    @field_validator("calories", "protein_g", "carbs_g", "fat_g")
    @classmethod
    def _round_macro(cls, value: float) -> float:
        return round(float(value), 1)

    @model_validator(mode="after")
    def _rollup_components(self) -> MealEntry:
        """Deterministically sums parent macros from child ingredients when present."""
        if self.components:
            self.calories = round(sum(c.calories for c in self.components), 1)
            self.protein_g = round(sum(c.protein_g for c in self.components), 1)
            self.carbs_g = round(sum(c.carbs_g for c in self.components), 1)
            self.fat_g = round(sum(c.fat_g for c in self.components), 1)
        return self


class DailyLog(BaseModel):
    """Date-keyed daily nutrition and activity ledger (`daily_logs/{YYYY-MM-DD}`)."""

    model_config = ConfigDict(extra="forbid")

    date: str
    meals: list[MealEntry] = Field(default_factory=list)
    totals: MacroTotals = Field(default_factory=MacroTotals)
    phase: Literal["cut", "maintenance", "bulk"] = "cut"
    target_calorie_delta: float = -500.0
    calorie_target: float | None = Field(default=None, ge=0.0)
    weight_lb: float | None = Field(default=None, gt=0.0)
    weight_note: str | None = None
    steps: int | None = Field(default=None, ge=0)
    calories_burned: float | None = Field(default=None, ge=0.0)
    active_calories: float | None = Field(default=None, ge=0.0)
    activity_source: Literal["manual", "pixel_watch"] | None = None
    wearable_synced_at: str | None = None
    updated_at: str = Field(default_factory=utc_now_iso)

    @field_validator("date")
    @classmethod
    def _check_date(cls, value: str) -> str:
        return _validate_iso_date(value)

    @field_validator("weight_lb")
    @classmethod
    def _round_weight(cls, value: float | None) -> float | None:
        return round(float(value), 1) if value is not None else None

    @model_validator(mode="after")
    def _sync_totals(self) -> DailyLog:
        self.totals = self.compute_totals()
        return self

    def compute_totals(self) -> MacroTotals:
        """Deterministically sums macros across all logged meals."""
        return MacroTotals(
            calories=sum(meal.calories for meal in self.meals),
            protein_g=sum(meal.protein_g for meal in self.meals),
            carbs_g=sum(meal.carbs_g for meal in self.meals),
            fat_g=sum(meal.fat_g for meal in self.meals),
        )

    def recalculate_totals(self) -> MacroTotals:
        """Recomputes and stores totals in place after meal list mutations."""
        self.totals = self.compute_totals()
        self.updated_at = utc_now_iso()
        return self.totals

    def effective_calorie_target(self, default_baseline: float = 2600.0) -> float:
        """Deterministically computes the day's calorie target.

        Priority:
            1. Explicit `calorie_target` override if set on the daily log.
            2. `calories_burned + target_calorie_delta` when daily burn is logged
               (e.g. 3,100 burned + (-500) cut delta = 2,600 kcal).
            3. `default_baseline` fallback (2,600 kcal).
        """
        if self.calorie_target is not None:
            return round(self.calorie_target, 1)
        if self.calories_burned is not None:
            return round(max(0.0, self.calories_burned + self.target_calorie_delta), 1)
        return round(default_baseline, 1)

    def to_firestore(self) -> dict[str, Any]:
        """Serializes the daily log to a Firestore-compatible dict."""
        self.totals = self.compute_totals()
        return self.model_dump(mode="python")

    @classmethod
    def from_firestore(cls, data: dict[str, Any]) -> DailyLog:
        """Hydrates and validates a DailyLog from a Firestore document dict."""
        return cls.model_validate(data)


class SetEntry(BaseModel):
    """A single working set inside a strength exercise."""

    model_config = ConfigDict(extra="forbid")

    reps: int = Field(..., gt=0)
    weight_lb: float = Field(..., ge=0.0)
    notes: str | None = None


class ExerciseEntry(BaseModel):
    """A single strength exercise with its logged sets."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(..., min_length=1)
    sets: list[SetEntry] = Field(..., min_length=1)
    notes: str | None = None


class WorkoutSession(BaseModel):
    """Strength-training session (`workouts/{YYYY-MM-DD}_{short_id}`)."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(..., min_length=1)
    date: str
    title: str = Field(..., min_length=1)
    location: str = Field(default="Life Time", min_length=1)
    exercises: list[ExerciseEntry] = Field(default_factory=list)
    duration_min: int | None = Field(default=None, ge=0)
    calories_burned: float | None = Field(default=None, ge=0.0)
    notes: str | None = None
    created_at: str = Field(default_factory=utc_now_iso)

    @field_validator("date")
    @classmethod
    def _check_date(cls, value: str) -> str:
        return _validate_iso_date(value)

    def to_firestore(self) -> dict[str, Any]:
        """Serializes the workout session to a Firestore-compatible dict."""
        return self.model_dump(mode="python")

    @classmethod
    def from_firestore(cls, data: dict[str, Any]) -> WorkoutSession:
        """Hydrates and validates a WorkoutSession from a Firestore document dict."""
        return cls.model_validate(data)


class StapleItem(BaseModel):
    """Verified recurring meal, brand, or composite recipe template (`staples/{slug}`)."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(..., min_length=1)
    name: str = Field(..., min_length=1)
    aliases: list[str] = Field(default_factory=list)
    serving_description: str = Field(..., min_length=1)
    calories: float = Field(default=0.0, ge=0.0)
    protein_g: float = Field(default=0.0, ge=0.0)
    carbs_g: float = Field(default=0.0, ge=0.0)
    fat_g: float = Field(default=0.0, ge=0.0)
    components: list[MealComponent] = Field(default_factory=list)
    verified: bool = True
    notes: str | None = None

    @field_validator("id")
    @classmethod
    def _check_slug(cls, value: str) -> str:
        if not _SLUG_RE.match(value):
            raise ValueError(
                "staple id must be a lowercase slug matching ^[a-z0-9][a-z0-9_-]*$"
            )
        return value

    @field_validator("calories", "protein_g", "carbs_g", "fat_g")
    @classmethod
    def _round_macro(cls, value: float) -> float:
        return round(float(value), 1)

    @model_validator(mode="after")
    def _rollup_components(self) -> StapleItem:
        """Deterministically sums recipe staple macros from child ingredients when present."""
        if self.components:
            self.calories = round(sum(c.calories for c in self.components), 1)
            self.protein_g = round(sum(c.protein_g for c in self.components), 1)
            self.carbs_g = round(sum(c.carbs_g for c in self.components), 1)
            self.fat_g = round(sum(c.fat_g for c in self.components), 1)
        return self

    def to_firestore(self) -> dict[str, Any]:
        """Serializes the staple item to a Firestore-compatible dict."""
        return self.model_dump(mode="python")

    @classmethod
    def from_firestore(cls, data: dict[str, Any]) -> StapleItem:
        """Hydrates and validates a StapleItem from a Firestore document dict."""
        return cls.model_validate(data)
