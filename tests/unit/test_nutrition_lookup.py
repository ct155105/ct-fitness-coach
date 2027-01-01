"""Unit tests verifying Layer 2 strict precedence: staples beat USDA/estimation."""

from __future__ import annotations

from fitness_coach.models import StapleItem
from fitness_coach.services.ledger import InMemoryLedgerStore, LedgerService
from fitness_coach.services.nutrition_lookup import lookup_food


def test_staple_lookup_takes_precedence_over_usda() -> None:
    store = InMemoryLedgerStore()
    ledger = LedgerService(store=store)
    ledger.save_staple(
        StapleItem(
            id="homemade_mocha_latte",
            name="Homemade Mocha Latte",
            aliases=["morning mocha", "mocha latte"],
            serving_description="1 mug (12 oz)",
            calories=185.0,
            protein_g=11.0,
            carbs_g=17.0,
            fat_g=7.5,
            verified=True,
        )
    )

    usda_called = False

    def fake_usda(query: str, limit: int) -> list[dict]:
        nonlocal usda_called
        usda_called = True
        return [
            {
                "fdc_id": 99999,
                "description": "Generic Cafe Mocha",
                "calories": 350.0,
                "protein_g": 6.0,
                "carbs_g": 45.0,
                "fat_g": 14.0,
            }
        ]

    res = lookup_food(
        query="Morning Mocha!",
        ledger=ledger,
        servings=1.0,
        usda_search_fn=fake_usda,
    )

    assert usda_called is False
    assert res.match_type == "staple"
    assert len(res.candidates) == 1
    assert res.candidates[0].staple_id == "homemade_mocha_latte"
    assert res.candidates[0].calories == 185.0
    assert res.candidates[0].protein_g == 11.0


def test_usda_fallback_scales_per_100g_when_not_a_staple() -> None:
    ledger = LedgerService(store=InMemoryLedgerStore())

    def fake_usda(query: str, limit: int) -> list[dict]:
        return [
            {
                "fdc_id": 171477,
                "description": "Chicken, broilers or fryers, breast, meat only, roasted",
                "calories": 165.0,
                "protein_g": 31.0,
                "carbs_g": 0.0,
                "fat_g": 3.6,
            },
            {
                "fdc_id": 171077,
                "description": "Chicken, broilers or fryers, breast, meat only, raw",
                "calories": 120.0,
                "protein_g": 22.5,
                "carbs_g": 0.0,
                "fat_g": 2.6,
            },
        ]

    res = lookup_food(
        query="grilled chicken breast",
        ledger=ledger,
        quantity_g=200.0,
        usda_search_fn=fake_usda,
        limit=2,
    )

    assert res.match_type == "usda"
    assert len(res.candidates) == 2
    assert res.candidates[0].calories == 330.0
    assert res.candidates[0].protein_g == 62.0
    assert res.candidates[0].source == "usda"
