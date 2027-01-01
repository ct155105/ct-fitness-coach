"""Live Firestore ADC smoke test covering models, staples, meals, edit/undo & workouts.

Run explicitly via:
    uv run pytest tests/integration/test_firestore_smoke.py -v
"""

from __future__ import annotations

import uuid

import pytest

from fitness_coach.models import (
    DailyLog,
    ExerciseEntry,
    MealEntry,
    SetEntry,
    StapleItem,
    WorkoutSession,
)
from fitness_coach.services import firestore_client
from fitness_coach.services.ledger import LedgerService


@pytest.mark.integration
def test_firestore_adc_round_trip_and_cleanup() -> None:
    suffix = uuid.uuid4().hex[:8]
    smoke_date = "2099-12-31"
    smoke_workout_id = f"2099-12-31_smoke_{suffix}"
    smoke_staple_id = f"smoke_test_staple_{suffix}"

    daily_log = DailyLog(
        date=smoke_date,
        calorie_target=2600.0,
        weight_lb=198.4,
        weight_note="smoke test fasted",
        steps=10000,
        calories_burned=2700.0,
        activity_source="manual",
        meals=[
            MealEntry(
                id=f"meal_{suffix}",
                name="Smoke Test Whey Shake",
                calories=240.0,
                protein_g=48.0,
                carbs_g=6.0,
                fat_g=2.5,
                source="staple",
                staple_id=smoke_staple_id,
            )
        ],
    )
    workout = WorkoutSession(
        id=smoke_workout_id,
        date=smoke_date,
        title="Smoke Test Lift",
        location="Life Time",
        exercises=[
            ExerciseEntry(
                name="Goblet Squat",
                sets=[SetEntry(reps=10, weight_lb=50.0)],
            )
        ],
    )
    staple = StapleItem(
        id=smoke_staple_id,
        name="Smoke Test Whey Shake",
        aliases=["smoke shake"],
        serving_description="2 scoops",
        calories=240.0,
        protein_g=48.0,
        carbs_g=6.0,
        fat_g=2.5,
    )

    try:
        firestore_client.save_daily_log(daily_log)
        firestore_client.save_workout(workout)
        firestore_client.save_staple(staple)

        assert firestore_client.get_daily_log(smoke_date) == daily_log
        assert firestore_client.get_workout(smoke_workout_id) == workout
        assert firestore_client.get_staple(smoke_staple_id) == staple

        # Verify Epic 2 LedgerService edit + undo cleanly update Firestore
        ledger = LedgerService()
        _, edited, summary = ledger.edit_last_meal(
            log_date=smoke_date, name="Edited Smoke Shake", calories=260.0
        )
        assert edited.name == "Edited Smoke Shake"
        assert summary.consumed.calories == 260.0

        _, removed, after_undo = ledger.undo_last_meal(log_date=smoke_date)
        assert removed is not None and removed.name == "Edited Smoke Shake"
        assert after_undo.consumed.calories == 0.0
        assert after_undo.meal_count == 0
    finally:
        firestore_client.delete_daily_log(smoke_date)
        firestore_client.delete_workout(smoke_workout_id)
        firestore_client.delete_staple(smoke_staple_id)

    assert firestore_client.get_daily_log(smoke_date) is None
    assert firestore_client.get_workout(smoke_workout_id) is None
    assert firestore_client.get_staple(smoke_staple_id) is None
