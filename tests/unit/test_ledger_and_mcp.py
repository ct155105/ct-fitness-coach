"""Unit tests for Layer 1 ledger operations, MCP tool handlers, Edit/Undo, and GenUI cards."""

from __future__ import annotations

from fitness_coach.mcp_server import FitnessToolHandlers
from fitness_coach.services.ledger import InMemoryLedgerStore, LedgerService


def _make_handlers() -> FitnessToolHandlers:
    ledger = LedgerService(store=InMemoryLedgerStore())
    ledger.list_staples(seed_if_empty=True)

    def fake_usda(query: str, limit: int) -> list[dict]:
        return [
            {
                "fdc_id": 1001,
                "description": f"{query.title()} (Grilled)",
                "calories": 200.0,
                "protein_g": 25.0,
                "carbs_g": 10.0,
                "fat_g": 6.0,
            },
            {
                "fdc_id": 1002,
                "description": f"{query.title()} (Deli Style)",
                "calories": 260.0,
                "protein_g": 20.0,
                "carbs_g": 22.0,
                "fat_g": 10.0,
            },
        ]

    return FitnessToolHandlers(ledger=ledger, usda_search_fn=fake_usda)


def test_log_meal_sums_staples_and_usda_deterministically() -> None:
    handlers = _make_handlers()
    res = handlers.log_meal(
        name="Morning Anchor",
        log_date="2026-12-31",
        items=[
            {"staple_id": "homemade_mocha_latte", "servings": 1.0},
            {"staple_id": "whey_protein_shake", "servings": 1.0},
            {
                "name": "2 Hard-Boiled Eggs",
                "calories": 144.0,
                "protein_g": 12.6,
                "carbs_g": 1.1,
                "fat_g": 9.5,
                "source": "usda",
            },
        ],
    )

    assert res["status"] == "success"
    assert res["meal"]["calories"] == 564.0
    assert res["meal"]["protein_g"] == 70.6
    assert res["ui_card"]["type"] == "meal_logged"
    assert res["ui_card"]["can_undo"] is True


def test_propose_photo_meal_does_not_write_to_ledger() -> None:
    handlers = _make_handlers()
    proposal = handlers.propose_photo_meal(
        name="Salmon & Rice Plate",
        items=[
            {
                "name": "Grilled Salmon",
                "calories": 360.0,
                "protein_g": 40.0,
                "carbs_g": 0.0,
                "fat_g": 20.0,
                "source": "usda",
            },
            {
                "name": "Jasmine Rice",
                "calories": 250.0,
                "protein_g": 5.0,
                "carbs_g": 55.0,
                "fat_g": 0.5,
                "source": "usda",
            },
        ],
    )

    assert proposal["status"] == "proposed"
    assert proposal["ui_card"]["type"] == "photo_confirm"
    assert proposal["ui_card"]["calories"] == 610.0
    assert proposal["ui_card"]["protein_g"] == 45.0
    # Strictly Hybrid Confirmation: ledger stays untouched until confirmed!
    log, _ = handlers.ledger.get_daily_summary("2026-12-31")
    assert len(log.meals) == 0


def test_edit_and_undo_last_meal_leave_no_orphans() -> None:
    handlers = _make_handlers()
    handlers.log_meal(
        name="Shake",
        log_date="2026-12-31",
        items=[{"staple_id": "whey_protein_shake"}],
    )
    handlers.log_meal(
        name="Lunch Mistake",
        log_date="2026-12-31",
        items=[
            {
                "name": "Lunch Mistake",
                "calories": 900.0,
                "protein_g": 30.0,
                "carbs_g": 100.0,
                "fat_g": 40.0,
                "source": "manual",
            }
        ],
    )

    edited = handlers.edit_last_entry(
        entry_type="meal",
        log_date="2026-12-31",
        name="Corrected Chicken Bowl",
        calories=620.0,
        protein_g=55.0,
    )
    assert edited["status"] == "success"
    assert edited["meal"]["name"] == "Corrected Chicken Bowl"
    assert edited["summary"]["consumed"]["calories"] == 860.0

    undone = handlers.undo_last_entry(entry_type="meal", log_date="2026-12-31")
    assert undone["status"] == "success"
    assert undone["removed"]["name"] == "Corrected Chicken Bowl"
    assert undone["summary"]["consumed"]["calories"] == 240.0
    assert undone["summary"]["meal_count"] == 1


def test_lookup_food_emits_meal_options_card_for_multiple_matches() -> None:
    handlers = _make_handlers()
    res = handlers.lookup_food("turkey club", quantity_g=150.0)
    assert res["status"] == "success"
    assert res["match_type"] == "usda"
    assert res["ui_card"]["type"] == "meal_options"
    assert len(res["ui_card"]["options"]) == 2


def test_workout_log_edit_and_undo() -> None:
    handlers = _make_handlers()
    logged = handlers.log_workout(
        title="Upper Body Push",
        log_date="2026-12-31",
        exercises=[
            {
                "name": "Incline Dumbbell Press",
                "sets": [
                    {"reps": 10, "weight_lb": 65.0},
                    {"reps": 8, "weight_lb": 70.0},
                ],
            }
        ],
    )
    assert logged["status"] == "success"
    assert logged["ui_card"]["type"] == "workout_logged"

    edited = handlers.edit_last_entry(
        entry_type="workout", title="Upper Push + Shoulders", duration_min=52
    )
    assert edited["status"] == "success"
    assert edited["workout"]["title"] == "Upper Push + Shoulders"
    assert edited["workout"]["duration_min"] == 52

    undone = handlers.undo_last_entry(entry_type="workout")
    assert undone["status"] == "success"
    assert handlers.ledger.list_workouts() == []


def test_save_staple_persists_verified_brand_for_future_lookups() -> None:
    handlers = _make_handlers()
    saved = handlers.save_staple(
        staple_id="on_gold_standard_whey",
        name="Optimum Nutrition Gold Standard Whey",
        aliases=["optimum nutrition whey", "optimal nutrition whey", "on whey"],
        serving_description="1 scoop (30.4g)",
        calories=120.0,
        protein_g=24.0,
        carbs_g=3.0,
        fat_g=1.5,
        verified=True,
    )
    assert saved["status"] == "success"

    found = handlers.lookup_food("Optimal Nutrition Whey", servings=2.0)
    assert found["status"] == "success"
    assert found["match_type"] == "staple"
    assert found["candidates"][0]["calories"] == 240.0
    assert found["candidates"][0]["protein_g"] == 48.0


def test_composite_staple_rollup_and_component_overrides() -> None:
    handlers = _make_handlers()
    saved = handlers.save_staple(
        staple_id="custom_protein_shake",
        name="Standard Protein Shake",
        aliases=["standard protein shake", "my shake"],
        serving_description="1 shake (2 scoops whey + 1 banana + 1 cup Fairlife)",
        components=[
            {
                "name": "Optimum Nutrition Whey",
                "quantity": 2.0,
                "unit": "scoop",
                "calories": 240.0,
                "protein_g": 48.0,
                "carbs_g": 6.0,
                "fat_g": 3.0,
                "source": "staple",
            },
            {
                "name": "Banana",
                "quantity": 1.0,
                "unit": "medium",
                "calories": 105.0,
                "protein_g": 1.3,
                "carbs_g": 27.0,
                "fat_g": 0.4,
                "source": "usda",
            },
            {
                "name": "Fairlife 2% Milk",
                "quantity": 1.0,
                "unit": "cup",
                "calories": 120.0,
                "protein_g": 13.0,
                "carbs_g": 6.0,
                "fat_g": 4.5,
                "source": "usda",
            },
        ],
    )
    assert saved["status"] == "success"
    assert saved["staple"]["calories"] == 465.0
    assert saved["staple"]["protein_g"] == 62.3
    assert len(saved["staple"]["components"]) == 3

    # Log with 1 scoop whey and 0.5 banana override
    logged = handlers.log_meal(
        name="Protein Shake (1 scoop, half banana)",
        log_date="2026-12-31",
        items=[
            {
                "staple_id": "custom_protein_shake",
                "component_overrides": {"whey": 1.0, "banana": 0.5},
            }
        ],
    )
    assert logged["status"] == "success"
    # 120 + 52.5 + 120 = 292.5 kcal; 24 + 0.65 (rounded 0.7) + 13 = 37.7g P
    assert logged["meal"]["calories"] == 292.5
    assert logged["meal"]["protein_g"] == 37.7
    assert len(logged["meal"]["components"]) == 3
    assert logged["meal"]["components"][0]["quantity"] == 1.0
    assert logged["meal"]["components"][1]["quantity"] == 0.5


def test_list_and_delete_staple_prevent_dummy_resurrection() -> None:
    handlers = _make_handlers()
    initial = handlers.list_staples()
    assert initial["status"] == "success"
    assert initial["count"] == 3

    deleted = handlers.delete_staple("homemade_mocha_latte")
    assert deleted["status"] == "success"
    assert deleted["removed"]["id"] == "homemade_mocha_latte"

    # Delete the rest and ensure auto-seeder does NOT resurrect dummy staples
    handlers.delete_staple("whey_protein_shake")
    handlers.delete_staple("boiled_eggs_2")
    assert handlers.ledger.list_staples(seed_if_empty=True) == []
    assert handlers.list_staples()["count"] == 0


def test_delete_workout_by_id_via_mcp_handler() -> None:
    handlers = _make_handlers()
    logged = handlers.log_workout(
        title="Arms",
        log_date="2027-01-01",
        exercises=[
            {"name": "Arm Curls", "sets": [{"reps": 8, "weight_lb": 35.0}]}
        ],
    )
    wid = logged["workout"]["id"]
    deleted = handlers.delete_workout(wid)
    assert deleted["status"] == "success"
    assert deleted["removed"]["id"] == wid
    assert handlers.ledger.list_workouts() == []
