"""Unit tests for Layer 1 deterministic macro math & remaining budgets."""

from __future__ import annotations

import pytest

from fitness_coach.models import DailyLog, MacroTotals, MealEntry
from fitness_coach.services.nutrition_math import (
    compute_daily_summary,
    scale_macros,
    scale_per_100g,
    sum_macros,
)


def test_scale_per_100g_and_sum_macros_are_deterministic() -> None:
    chicken = scale_per_100g(
        {"calories": 165.0, "protein_g": 31.0, "carbs_g": 0.0, "fat_g": 3.6},
        quantity_g=170.0,
    )
    rice = scale_per_100g(
        {"calories": 130.0, "protein_g": 2.7, "carbs_g": 28.2, "fat_g": 0.3},
        quantity_g=200.0,
    )
    total = sum_macros([chicken, rice])

    assert chicken == MacroTotals(calories=280.5, protein_g=52.7, carbs_g=0.0, fat_g=6.1)
    assert rice == MacroTotals(calories=260.0, protein_g=5.4, carbs_g=56.4, fat_g=0.6)
    assert total == MacroTotals(calories=540.5, protein_g=58.1, carbs_g=56.4, fat_g=6.7)


def test_scale_macros_rejects_negative_multiplier() -> None:
    with pytest.raises(ValueError):
        scale_macros(MacroTotals(calories=100, protein_g=10, carbs_g=10, fat_g=2), -0.5)


def test_compute_daily_summary_remaining_budget_and_early_anchor() -> None:
    log = DailyLog(
        date="2026-12-31",
        phase="cut",
        target_calorie_delta=-500.0,
        calories_burned=3120.0,
        steps=10420,
        weight_lb=198.4,
        meals=[
            MealEntry(
                id="m1",
                name="Homemade Mocha Latte",
                calories=180.0,
                protein_g=10.0,
                carbs_g=18.0,
                fat_g=7.0,
                source="staple",
                staple_id="homemade_mocha_latte",
                logged_at="2026-12-31T07:00:00-05:00",
            ),
            MealEntry(
                id="m2",
                name="Whey Protein Shake",
                calories=240.0,
                protein_g=48.0,
                carbs_g=6.0,
                fat_g=2.5,
                source="staple",
                staple_id="whey_protein_shake",
                logged_at="2026-12-31T08:15:00-05:00",
            ),
            MealEntry(
                id="m3",
                name="Grilled Chicken Bowl",
                calories=640.0,
                protein_g=58.0,
                carbs_g=62.0,
                fat_g=16.0,
                source="usda",
                logged_at="2026-12-31T13:10:00-05:00",
            ),
        ],
    )

    summary = compute_daily_summary(log, tz_name="America/New_York")

    assert summary.effective_calorie_target == 2620.0
    assert summary.consumed.calories == 1060.0
    assert summary.consumed.protein_g == 116.0
    assert summary.remaining_calories == 1560.0
    assert summary.remaining_protein_min == 64.0
    assert summary.early_protein_g == 58.0
    assert summary.early_anchor_hit is True
    assert summary.meal_count == 3
