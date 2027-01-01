"""Pure deterministic macro math & daily budget summaries (Layer 1 — zero ADK imports).

All arithmetic lives here so the LLM never adds calories, scales gram weights,
or computes remaining budgets mentally.
"""

from __future__ import annotations

from datetime import date as date_cls
from datetime import datetime
from typing import Literal, Sequence
from zoneinfo import ZoneInfo

from pydantic import BaseModel, ConfigDict

from fitness_coach import config
from fitness_coach.models import DailyLog, MacroTotals, MealEntry


def today_iso(tz_name: str | None = None) -> str:
    """Returns today's ISO date string (YYYY-MM-DD) in Chris's local timezone."""
    tz = ZoneInfo(tz_name or config.LOCAL_TIMEZONE)
    return datetime.now(tz).date().isoformat()


def _is_early_meal(meal: MealEntry, tz_name: str | None = None) -> bool:
    """Returns True if a meal was logged before the early-protein cutoff hour locally."""
    try:
        dt = datetime.fromisoformat(meal.logged_at)
    except ValueError:
        return False
    tz = ZoneInfo(tz_name or config.LOCAL_TIMEZONE)
    local_dt = dt.astimezone(tz) if dt.tzinfo else dt.replace(tzinfo=tz)
    return local_dt.hour < config.EARLY_PROTEIN_CUTOFF_HOUR


class DailySummary(BaseModel):
    """Deterministic daily nutrition, macro budget, and activity summary."""

    model_config = ConfigDict(extra="forbid")

    date: str
    phase: Literal["cut", "maintenance", "bulk"]
    target_calorie_delta: float
    calories_burned: float | None = None
    active_calories: float | None = None
    effective_calorie_target: float
    consumed: MacroTotals
    remaining_calories: float
    protein_target_min: float = config.DEFAULT_DAILY_PROTEIN_MIN_G
    protein_target_max: float = config.DEFAULT_DAILY_PROTEIN_MAX_G
    remaining_protein_min: float
    early_protein_g: float
    early_anchor_hit: bool
    weight_lb: float | None = None
    steps: int | None = None
    meal_count: int


def scale_per_100g(per_100g: dict[str, float], quantity_g: float) -> MacroTotals:
    """Deterministically scales per-100g nutrient values to a given gram weight."""
    if quantity_g < 0:
        raise ValueError("quantity_g must be non-negative")
    factor = quantity_g / 100.0
    return MacroTotals(
        calories=round(float(per_100g.get("calories", 0.0)) * factor, 1),
        protein_g=round(float(per_100g.get("protein_g", 0.0)) * factor, 1),
        carbs_g=round(float(per_100g.get("carbs_g", 0.0)) * factor, 1),
        fat_g=round(float(per_100g.get("fat_g", 0.0)) * factor, 1),
    )


def scale_macros(macros: MacroTotals, multiplier: float) -> MacroTotals:
    """Scales a MacroTotals object by a serving multiplier (e.g., 0.75, 1.0, 1.5)."""
    if multiplier < 0:
        raise ValueError("multiplier must be non-negative")
    return MacroTotals(
        calories=round(macros.calories * multiplier, 1),
        protein_g=round(macros.protein_g * multiplier, 1),
        carbs_g=round(macros.carbs_g * multiplier, 1),
        fat_g=round(macros.fat_g * multiplier, 1),
    )


def sum_macros(items: Sequence[MacroTotals | MealEntry]) -> MacroTotals:
    """Deterministically sums macros across multiple items or meal entries."""
    return MacroTotals(
        calories=round(sum(item.calories for item in items), 1),
        protein_g=round(sum(item.protein_g for item in items), 1),
        carbs_g=round(sum(item.carbs_g for item in items), 1),
        fat_g=round(sum(item.fat_g for item in items), 1),
    )


def compute_daily_summary(
    log: DailyLog,
    tz_name: str | None = None,
) -> DailySummary:
    """Computes exact consumed totals, effective target, and remaining budgets."""
    consumed = sum_macros(log.meals)
    effective_target = log.effective_calorie_target(
        default_baseline=config.DEFAULT_DAILY_CALORIE_TARGET
    )
    remaining_calories = round(effective_target - consumed.calories, 1)
    remaining_protein_min = round(
        max(0.0, config.DEFAULT_DAILY_PROTEIN_MIN_G - consumed.protein_g), 1
    )
    early_protein = round(
        sum(m.protein_g for m in log.meals if _is_early_meal(m, tz_name=tz_name)), 1
    )

    return DailySummary(
        date=log.date,
        phase=log.phase,
        target_calorie_delta=log.target_calorie_delta,
        calories_burned=log.calories_burned,
        active_calories=log.active_calories,
        effective_calorie_target=effective_target,
        consumed=consumed,
        remaining_calories=remaining_calories,
        protein_target_min=config.DEFAULT_DAILY_PROTEIN_MIN_G,
        protein_target_max=config.DEFAULT_DAILY_PROTEIN_MAX_G,
        remaining_protein_min=remaining_protein_min,
        early_protein_g=early_protein,
        early_anchor_hit=early_protein >= config.EARLY_PROTEIN_ANCHOR_MIN_G,
        weight_lb=log.weight_lb,
        steps=log.steps,
        meal_count=len(log.meals),
    )


def validate_date_or_today(log_date: str | None, tz_name: str | None = None) -> str:
    """Returns validated ISO date string, defaulting to local today when omitted."""
    if not log_date:
        return today_iso(tz_name=tz_name)
    date_cls.fromisoformat(log_date)
    return log_date
