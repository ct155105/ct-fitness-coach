"""Layer 1 Ledger service: atomic meal, staple, weight, activity & workout CRUD.

Uses a lightweight `LedgerStore` protocol so production runs against Firestore
via `firestore_client.py`, while unit tests inject `InMemoryLedgerStore` for
instant (<10ms) offline verification with zero network calls.
"""

from __future__ import annotations

import re
import uuid
from typing import Literal, Protocol

from fitness_coach.models import (
    DailyLog,
    ExerciseEntry,
    MacroTotals,
    MealComponent,
    MealEntry,
    SetEntry,
    StapleItem,
    WorkoutSession,
    utc_now_iso,
)
from fitness_coach.services import firestore_client
from fitness_coach.services.nutrition_math import (
    DailySummary,
    compute_daily_summary,
    scale_macros,
    validate_date_or_today,
)

_NORM_RE = re.compile(r"[^a-z0-9]+")

DEFAULT_STARTER_STAPLES: list[StapleItem] = [
    StapleItem(
        id="homemade_mocha_latte",
        name="Homemade Mocha Latte",
        aliases=["mocha latte", "morning mocha", "homemade mocha", "mocha"],
        serving_description="1 mug (starter estimate — confirm exact recipe)",
        calories=180.0,
        protein_g=10.0,
        carbs_g=18.0,
        fat_g=7.0,
        verified=False,
        notes="Starter placeholder — update with exact milk/cocoa macros in Owner QC.",
    ),
    StapleItem(
        id="whey_protein_shake",
        name="Whey Protein Shake",
        aliases=["whey shake", "protein shake", "whey", "scoop of whey"],
        serving_description="2 scoops whey in water (starter estimate — confirm brand)",
        calories=240.0,
        protein_g=48.0,
        carbs_g=6.0,
        fat_g=2.5,
        verified=False,
        notes="Starter placeholder — update with exact brand/scoop macros in Owner QC.",
    ),
    StapleItem(
        id="boiled_eggs_2",
        name="2 Hard-Boiled Eggs",
        aliases=["two hard-boiled eggs", "two boiled eggs", "2 boiled eggs", "hard boiled eggs"],
        serving_description="2 large eggs",
        calories=144.0,
        protein_g=12.6,
        carbs_g=1.1,
        fat_g=9.5,
        verified=True,
        notes="USDA SR Legacy baseline for 2 large hard-boiled eggs.",
    ),
]


def _normalize(text: str) -> str:
    return _NORM_RE.sub(" ", text.strip().lower()).strip()


class LedgerStore(Protocol):
    """Storage backend protocol for DailyLog, WorkoutSession, and StapleItem."""

    def get_daily_log(self, log_date: str) -> DailyLog | None: ...
    def save_daily_log(self, log: DailyLog) -> DailyLog: ...
    def delete_daily_log(self, log_date: str) -> None: ...

    def get_workout(self, workout_id: str) -> WorkoutSession | None: ...
    def save_workout(self, workout: WorkoutSession) -> WorkoutSession: ...
    def list_recent_workouts(self, limit: int = 20) -> list[WorkoutSession]: ...
    def delete_workout(self, workout_id: str) -> None: ...

    def get_staple(self, staple_id: str) -> StapleItem | None: ...
    def save_staple(self, staple: StapleItem) -> StapleItem: ...
    def list_staples(self) -> list[StapleItem]: ...
    def delete_staple(self, staple_id: str) -> None: ...


class FirestoreLedgerStore:
    """Production LedgerStore backed by Cloud Firestore via ADC."""

    def get_daily_log(self, log_date: str) -> DailyLog | None:
        return firestore_client.get_daily_log(log_date)

    def save_daily_log(self, log: DailyLog) -> DailyLog:
        return firestore_client.save_daily_log(log)

    def delete_daily_log(self, log_date: str) -> None:
        firestore_client.delete_daily_log(log_date)

    def get_workout(self, workout_id: str) -> WorkoutSession | None:
        return firestore_client.get_workout(workout_id)

    def save_workout(self, workout: WorkoutSession) -> WorkoutSession:
        return firestore_client.save_workout(workout)

    def list_recent_workouts(self, limit: int = 20) -> list[WorkoutSession]:
        return firestore_client.list_recent_workouts(limit=limit)

    def delete_workout(self, workout_id: str) -> None:
        firestore_client.delete_workout(workout_id)

    def get_staple(self, staple_id: str) -> StapleItem | None:
        return firestore_client.get_staple(staple_id)

    def save_staple(self, staple: StapleItem) -> StapleItem:
        return firestore_client.save_staple(staple)

    def list_staples(self) -> list[StapleItem]:
        return firestore_client.list_staples()

    def delete_staple(self, staple_id: str) -> None:
        firestore_client.delete_staple(staple_id)


class InMemoryLedgerStore:
    """Fast in-memory store for deterministic offline unit tests."""

    def __init__(self) -> None:
        self.daily_logs: dict[str, DailyLog] = {}
        self.workouts: dict[str, WorkoutSession] = {}
        self.staples: dict[str, StapleItem] = {}

    def get_daily_log(self, log_date: str) -> DailyLog | None:
        doc = self.daily_logs.get(log_date)
        return DailyLog.from_firestore(doc.to_firestore()) if doc else None

    def save_daily_log(self, log: DailyLog) -> DailyLog:
        copy = DailyLog.from_firestore(log.to_firestore())
        self.daily_logs[log.date] = copy
        return copy

    def delete_daily_log(self, log_date: str) -> None:
        self.daily_logs.pop(log_date, None)

    def get_workout(self, workout_id: str) -> WorkoutSession | None:
        doc = self.workouts.get(workout_id)
        return WorkoutSession.from_firestore(doc.to_firestore()) if doc else None

    def save_workout(self, workout: WorkoutSession) -> WorkoutSession:
        copy = WorkoutSession.from_firestore(workout.to_firestore())
        self.workouts[workout.id] = copy
        return copy

    def list_recent_workouts(self, limit: int = 20) -> list[WorkoutSession]:
        ordered = sorted(
            self.workouts.values(), key=lambda w: w.created_at, reverse=True
        )
        return [WorkoutSession.from_firestore(w.to_firestore()) for w in ordered[:limit]]

    def delete_workout(self, workout_id: str) -> None:
        self.workouts.pop(workout_id, None)

    def get_staple(self, staple_id: str) -> StapleItem | None:
        doc = self.staples.get(staple_id)
        return StapleItem.from_firestore(doc.to_firestore()) if doc else None

    def save_staple(self, staple: StapleItem) -> StapleItem:
        copy = StapleItem.from_firestore(staple.to_firestore())
        self.staples[staple.id] = copy
        return copy

    def list_staples(self) -> list[StapleItem]:
        return sorted(
            [StapleItem.from_firestore(s.to_firestore()) for s in self.staples.values()],
            key=lambda s: s.name.lower(),
        )

    def delete_staple(self, staple_id: str) -> None:
        self.staples.pop(staple_id, None)


class LedgerService:
    """High-level Layer 1 fitness & nutrition ledger operations."""

    def __init__(self, store: LedgerStore | None = None) -> None:
        self.store: LedgerStore = store or FirestoreLedgerStore()
        self._staples_initialized = False

    # --- Daily Log & Summary ---

    def get_or_create_daily_log(self, log_date: str | None = None) -> DailyLog:
        resolved_date = validate_date_or_today(log_date)
        existing = self.store.get_daily_log(resolved_date)
        return existing if existing is not None else DailyLog(date=resolved_date)

    def get_daily_summary(self, log_date: str | None = None) -> tuple[DailyLog, DailySummary]:
        log = self.get_or_create_daily_log(log_date)
        return log, compute_daily_summary(log)

    # --- Staples ---

    def list_staples(self, seed_if_empty: bool = False) -> list[StapleItem]:
        staples = self.store.list_staples()
        if staples:
            self._staples_initialized = True
        elif seed_if_empty and not self._staples_initialized:
            for item in DEFAULT_STARTER_STAPLES:
                self.store.save_staple(item)
            self._staples_initialized = True
            staples = self.store.list_staples()
        return staples

    def save_staple(self, staple: StapleItem) -> StapleItem:
        self._staples_initialized = True
        return self.store.save_staple(staple)

    def delete_staple(self, staple_id: str) -> StapleItem | None:
        self._staples_initialized = True
        existing = self.store.get_staple(staple_id)
        if existing is None:
            return None
        self.store.delete_staple(staple_id)
        return existing

    def find_staple_match(self, query: str) -> StapleItem | None:
        """Matches a query against staple IDs, names, and aliases deterministically."""
        norm_q = _normalize(query)
        if not norm_q:
            return None
        for staple in self.store.list_staples():
            candidates = [_normalize(staple.id), _normalize(staple.name)]
            candidates.extend(_normalize(alias) for alias in staple.aliases)
            if norm_q in candidates:
                return staple
        return None

    # --- Meals ---

    def log_meal_entry(
        self,
        name: str,
        calories: float = 0.0,
        protein_g: float = 0.0,
        carbs_g: float = 0.0,
        fat_g: float = 0.0,
        source: Literal["staple", "usda", "manual"] = "manual",
        staple_id: str | None = None,
        components: list[MealComponent] | None = None,
        notes: str | None = None,
        log_date: str | None = None,
        logged_at: str | None = None,
    ) -> tuple[DailyLog, MealEntry, DailySummary]:
        log = self.get_or_create_daily_log(log_date)
        entry = MealEntry(
            id=f"meal_{uuid.uuid4().hex[:10]}",
            name=name,
            calories=calories,
            protein_g=protein_g,
            carbs_g=carbs_g,
            fat_g=fat_g,
            source=source,
            staple_id=staple_id,
            components=components or [],
            logged_at=logged_at or utc_now_iso(),
            notes=notes,
        )
        log.meals.append(entry)
        log.recalculate_totals()
        saved = self.store.save_daily_log(log)
        return saved, entry, compute_daily_summary(saved)

    def log_staple(
        self,
        staple_id: str,
        multiplier: float = 1.0,
        log_date: str | None = None,
        notes: str | None = None,
        components: list[MealComponent] | None = None,
    ) -> tuple[DailyLog, MealEntry, DailySummary]:
        staple = self.store.get_staple(staple_id)
        if staple is None:
            raise KeyError(f"Staple '{staple_id}' not found.")

        resolved_components: list[MealComponent] = []
        if components:
            resolved_components = list(components)
            label = f"{staple.name} (Custom)"
            return self.log_meal_entry(
                name=label,
                source="staple",
                staple_id=staple.id,
                components=resolved_components,
                notes=notes,
                log_date=log_date,
            )

        if staple.components:
            for comp in staple.components:
                scaled_comp = scale_macros(
                    MacroTotals(
                        calories=comp.calories,
                        protein_g=comp.protein_g,
                        carbs_g=comp.carbs_g,
                        fat_g=comp.fat_g,
                    ),
                    multiplier,
                )
                resolved_components.append(
                    comp.model_copy(
                        update={
                            "quantity": round(comp.quantity * multiplier, 2),
                            "calories": scaled_comp.calories,
                            "protein_g": scaled_comp.protein_g,
                            "carbs_g": scaled_comp.carbs_g,
                            "fat_g": scaled_comp.fat_g,
                        }
                    )
                )

        scaled = scale_macros(
            MacroTotals(
                calories=staple.calories,
                protein_g=staple.protein_g,
                carbs_g=staple.carbs_g,
                fat_g=staple.fat_g,
            ),
            multiplier,
        )
        label = staple.name if multiplier == 1.0 else f"{staple.name} ({multiplier:g}x)"
        return self.log_meal_entry(
            name=label,
            calories=scaled.calories,
            protein_g=scaled.protein_g,
            carbs_g=scaled.carbs_g,
            fat_g=scaled.fat_g,
            source="staple",
            staple_id=staple.id,
            components=resolved_components,
            notes=notes,
            log_date=log_date,
        )

    def edit_last_meal(
        self,
        log_date: str | None = None,
        name: str | None = None,
        calories: float | None = None,
        protein_g: float | None = None,
        carbs_g: float | None = None,
        fat_g: float | None = None,
        components: list[MealComponent] | None = None,
        notes: str | None = None,
    ) -> tuple[DailyLog, MealEntry, DailySummary]:
        log = self.get_or_create_daily_log(log_date)
        if not log.meals:
            raise ValueError(f"No meals logged for {log.date} to edit.")
        last = log.meals[-1]
        updates: dict = {
            k: v
            for k, v in {
                "name": name,
                "calories": calories,
                "protein_g": protein_g,
                "carbs_g": carbs_g,
                "fat_g": fat_g,
                "notes": notes,
            }.items()
            if v is not None
        }
        if components is not None:
            updates["components"] = components
        elif any(k in updates for k in ("calories", "protein_g", "carbs_g", "fat_g")):
            # Explicit top-level macro override replaces stale child rollup
            updates["components"] = []
        updated = last.model_copy(update=updates)
        # Re-validate updated fields (rounding & non-negative constraints)
        validated = MealEntry.model_validate(updated.model_dump())
        log.meals[-1] = validated
        log.recalculate_totals()
        saved = self.store.save_daily_log(log)
        return saved, validated, compute_daily_summary(saved)

    def undo_last_meal(
        self, log_date: str | None = None
    ) -> tuple[DailyLog, MealEntry | None, DailySummary]:
        log = self.get_or_create_daily_log(log_date)
        if not log.meals:
            return log, None, compute_daily_summary(log)
        removed = log.meals.pop()
        log.recalculate_totals()
        saved = self.store.save_daily_log(log)
        return saved, removed, compute_daily_summary(saved)

    def delete_meal_by_id(
        self, meal_id: str, log_date: str | None = None
    ) -> tuple[DailyLog, MealEntry | None, DailySummary]:
        log = self.get_or_create_daily_log(log_date)
        removed: MealEntry | None = None
        kept: list[MealEntry] = []
        for meal in log.meals:
            if meal.id == meal_id and removed is None:
                removed = meal
            else:
                kept.append(meal)
        if removed is None:
            return log, None, compute_daily_summary(log)
        log.meals = kept
        log.recalculate_totals()
        saved = self.store.save_daily_log(log)
        return saved, removed, compute_daily_summary(saved)

    # --- Biometrics & Activity ---

    def log_weight(
        self,
        weight_lb: float,
        note: str | None = None,
        log_date: str | None = None,
    ) -> tuple[DailyLog, DailySummary]:
        log = self.get_or_create_daily_log(log_date)
        log.weight_lb = round(float(weight_lb), 1)
        if note is not None:
            log.weight_note = note
        log.updated_at = utc_now_iso()
        validated = DailyLog.model_validate(log.model_dump())
        saved = self.store.save_daily_log(validated)
        return saved, compute_daily_summary(saved)

    def update_activity(
        self,
        log_date: str | None = None,
        steps: int | None = None,
        calories_burned: float | None = None,
        active_calories: float | None = None,
        phase: Literal["cut", "maintenance", "bulk"] | None = None,
        target_calorie_delta: float | None = None,
        calorie_target: float | None = None,
        activity_source: Literal["manual", "pixel_watch"] | None = None,
    ) -> tuple[DailyLog, DailySummary]:
        log = self.get_or_create_daily_log(log_date)
        if steps is not None:
            log.steps = steps
        if calories_burned is not None:
            log.calories_burned = round(float(calories_burned), 1)
        if active_calories is not None:
            log.active_calories = round(float(active_calories), 1)
        if phase is not None:
            log.phase = phase
            if target_calorie_delta is None:
                log.target_calorie_delta = {
                    "cut": -500.0,
                    "maintenance": 0.0,
                    "bulk": 250.0,
                }[phase]
        if target_calorie_delta is not None:
            log.target_calorie_delta = round(float(target_calorie_delta), 1)
        if calorie_target is not None:
            log.calorie_target = round(float(calorie_target), 1)
        if activity_source is not None:
            log.activity_source = activity_source
        log.updated_at = utc_now_iso()
        validated = DailyLog.model_validate(log.model_dump())
        saved = self.store.save_daily_log(validated)
        return saved, compute_daily_summary(saved)

    # --- Workouts ---

    def log_workout(
        self,
        title: str,
        exercises: list[dict],
        location: str = "Life Time",
        duration_min: int | None = None,
        calories_burned: float | None = None,
        notes: str | None = None,
        log_date: str | None = None,
    ) -> WorkoutSession:
        resolved_date = validate_date_or_today(log_date)
        parsed_exercises = [
            ExerciseEntry(
                name=ex["name"],
                sets=[SetEntry(**s) for s in ex["sets"]],
                notes=ex.get("notes"),
            )
            for ex in exercises
        ]
        workout = WorkoutSession(
            id=f"{resolved_date}_{uuid.uuid4().hex[:6]}",
            date=resolved_date,
            title=title,
            location=location,
            exercises=parsed_exercises,
            duration_min=duration_min,
            calories_burned=calories_burned,
            notes=notes,
        )
        return self.store.save_workout(workout)

    def list_workouts(self, limit: int = 20) -> list[WorkoutSession]:
        return self.store.list_recent_workouts(limit=limit)

    def delete_workout(self, workout_id: str) -> WorkoutSession | None:
        existing = self.store.get_workout(workout_id)
        if existing is None:
            return None
        self.store.delete_workout(workout_id)
        return existing

    def update_workout(
        self,
        workout_id: str,
        title: str | None = None,
        exercises: list[dict] | None = None,
        location: str | None = None,
        duration_min: int | None = None,
        calories_burned: float | None = None,
        notes: str | None = None,
    ) -> WorkoutSession | None:
        existing = self.store.get_workout(workout_id)
        if existing is None:
            return None
        updates: dict = {}
        if title is not None:
            updates["title"] = title
        if location is not None:
            updates["location"] = location
        if duration_min is not None:
            updates["duration_min"] = duration_min
        if calories_burned is not None:
            updates["calories_burned"] = calories_burned
        if notes is not None:
            updates["notes"] = notes
        if exercises is not None:
            updates["exercises"] = [
                ExerciseEntry(
                    name=ex["name"],
                    sets=[SetEntry(**s) for s in ex["sets"]],
                    notes=ex.get("notes"),
                )
                for ex in exercises
            ]
        updated = WorkoutSession.model_validate(
            existing.model_copy(update=updates).model_dump()
        )
        return self.store.save_workout(updated)

    def edit_last_workout(
        self,
        title: str | None = None,
        exercises: list[dict] | None = None,
        duration_min: int | None = None,
        notes: str | None = None,
    ) -> WorkoutSession:
        recent = self.store.list_recent_workouts(limit=1)
        if not recent:
            raise ValueError("No workouts logged yet to edit.")
        last = recent[0]
        updates: dict = {}
        if title is not None:
            updates["title"] = title
        if duration_min is not None:
            updates["duration_min"] = duration_min
        if notes is not None:
            updates["notes"] = notes
        if exercises is not None:
            updates["exercises"] = [
                ExerciseEntry(
                    name=ex["name"],
                    sets=[SetEntry(**s) for s in ex["sets"]],
                    notes=ex.get("notes"),
                )
                for ex in exercises
            ]
        updated = WorkoutSession.model_validate(
            last.model_copy(update=updates).model_dump()
        )
        return self.store.save_workout(updated)

    def undo_last_workout(self) -> WorkoutSession | None:
        recent = self.store.list_recent_workouts(limit=1)
        if not recent:
            return None
        last = recent[0]
        self.store.delete_workout(last.id)
        return last
