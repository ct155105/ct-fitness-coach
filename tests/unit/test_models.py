"""Offline schema validation tests for DailyLog, WorkoutSession, and StapleItem."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from fitness_coach.models import (
    DailyLog,
    ExerciseEntry,
    MealEntry,
    SetEntry,
    StapleItem,
    WorkoutSession,
)


def test_daily_log_computes_deterministic_totals_and_round_trips() -> None:
    log = DailyLog(
        date="2026-12-31",
        calorie_target=2600.0,
        weight_lb=198.44,
        weight_note="fasted morning",
        steps=10420,
        calories_burned=2850.5,
        active_calories=650.2,
        activity_source="pixel_watch",
        meals=[
            MealEntry(
                id="m1",
                name="Homemade Mocha Latte",
                calories=180.4,
                protein_g=10.2,
                carbs_g=18.1,
                fat_g=7.3,
                source="staple",
                staple_id="homemade_mocha_latte",
            ),
            MealEntry(
                id="m2",
                name="Whey Protein Shake",
                calories=240.3,
                protein_g=48.1,
                carbs_g=6.2,
                fat_g=2.4,
                source="staple",
                staple_id="whey_protein_shake",
            ),
        ],
    )

    assert log.totals.calories == 420.7
    assert log.totals.protein_g == 58.3
    assert log.totals.carbs_g == 24.3
    assert log.totals.fat_g == 9.7
    assert log.phase == "cut"
    assert log.target_calorie_delta == -500.0
    assert log.weight_lb == 198.4
    assert log.weight_note == "fasted morning"

    payload = log.to_firestore()
    restored = DailyLog.from_firestore(payload)
    assert restored == log


def test_daily_log_effective_calorie_target_respects_phase_and_burn() -> None:
    cut_day = DailyLog(date="2026-12-31", calories_burned=3150.0)
    assert cut_day.effective_calorie_target() == 2650.0

    maintenance_day = DailyLog(
        date="2026-12-31",
        phase="maintenance",
        target_calorie_delta=0.0,
        calories_burned=2900.0,
    )
    assert maintenance_day.effective_calorie_target() == 2900.0

    override_day = DailyLog(
        date="2026-12-31",
        calories_burned=3100.0,
        calorie_target=2400.0,
    )
    assert override_day.effective_calorie_target() == 2400.0

    fallback_day = DailyLog(date="2026-12-31")
    assert fallback_day.effective_calorie_target() == 2600.0


def test_daily_log_rejects_invalid_date_and_negative_values() -> None:
    with pytest.raises(ValidationError):
        DailyLog(date="12-31-2026")

    with pytest.raises(ValidationError):
        DailyLog(date="2026-02-30")

    with pytest.raises(ValidationError):
        DailyLog(date="2026-12-31", steps=-100)

    with pytest.raises(ValidationError):
        DailyLog(date="2026-12-31", weight_lb=0.0)

    with pytest.raises(ValidationError):
        MealEntry(
            id="bad",
            name="Impossible Meal",
            calories=-10.0,
            protein_g=10.0,
            carbs_g=10.0,
            fat_g=5.0,
        )


def test_workout_session_validates_and_round_trips() -> None:
    workout = WorkoutSession(
        id="2026-12-31_upper",
        date="2026-12-31",
        title="Upper Body Push",
        location="Life Time",
        duration_min=55,
        calories_burned=380.0,
        exercises=[
            ExerciseEntry(
                name="Incline Dumbbell Press",
                sets=[
                    SetEntry(reps=10, weight_lb=65.0),
                    SetEntry(reps=8, weight_lb=70.0, notes="last rep slow"),
                ],
            )
        ],
        notes="Felt strong after early protein anchor.",
    )

    restored = WorkoutSession.from_firestore(workout.to_firestore())
    assert restored == workout


def test_workout_session_rejects_invalid_sets() -> None:
    with pytest.raises(ValidationError):
        SetEntry(reps=0, weight_lb=50.0)

    with pytest.raises(ValidationError):
        SetEntry(reps=8, weight_lb=-5.0)

    with pytest.raises(ValidationError):
        ExerciseEntry(name="Bench Press", sets=[])


def test_staple_item_validates_slug_and_round_trips() -> None:
    staple = StapleItem(
        id="homemade_mocha_latte",
        name="Homemade Mocha Latte",
        aliases=["mocha latte", "morning mocha"],
        serving_description="1 mug (12 oz)",
        calories=180.0,
        protein_g=10.0,
        carbs_g=18.0,
        fat_g=7.0,
        verified=True,
    )

    restored = StapleItem.from_firestore(staple.to_firestore())
    assert restored == staple


def test_staple_item_rejects_bad_slug() -> None:
    with pytest.raises(ValidationError):
        StapleItem(
            id="Homemade Mocha Latte!",
            name="Homemade Mocha Latte",
            serving_description="1 mug",
            calories=180.0,
            protein_g=10.0,
            carbs_g=18.0,
            fat_g=7.0,
        )
