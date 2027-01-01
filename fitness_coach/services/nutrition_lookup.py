"""Layer 2 Nutrition Lookup: strict precedence (Staples -> USDA FDC -> Miss).

Guarantees verified recurring staples ALWAYS take precedence over USDA search
or LLM estimation, and scales USDA per-100g values deterministically in Python.
"""

from __future__ import annotations

from typing import Any, Callable, Literal

from pydantic import BaseModel, ConfigDict

from fitness_coach.services import usda_fdc
from fitness_coach.services.ledger import LedgerService
from fitness_coach.services.nutrition_math import scale_macros, scale_per_100g
from fitness_coach.models import MacroTotals


class FoodCandidate(BaseModel):
    """A single resolved nutrition candidate ready for deterministic logging."""

    model_config = ConfigDict(extra="forbid")

    name: str
    source: Literal["staple", "usda"]
    staple_id: str | None = None
    fdc_id: int | None = None
    serving_description: str
    calories: float
    protein_g: float
    carbs_g: float
    fat_g: float
    verified: bool = True


class FoodLookupResult(BaseModel):
    """Result of Layer 2 nutrition resolution."""

    model_config = ConfigDict(extra="forbid")

    query: str
    match_type: Literal["staple", "usda", "none"]
    candidates: list[FoodCandidate]


def lookup_food(
    query: str,
    ledger: LedgerService,
    quantity_g: float = 100.0,
    servings: float = 1.0,
    usda_search_fn: Callable[[str, int], list[dict[str, Any]]] | None = None,
    limit: int = 3,
) -> FoodLookupResult:
    """Resolves a food item checking verified staples first, then USDA FDC."""
    # 1. Strict Layer 2 priority: Firestore staples ALWAYS win over USDA/estimation.
    staple = ledger.find_staple_match(query)
    if staple is not None:
        scaled = scale_macros(
            MacroTotals(
                calories=staple.calories,
                protein_g=staple.protein_g,
                carbs_g=staple.carbs_g,
                fat_g=staple.fat_g,
            ),
            servings,
        )
        serving_desc = (
            staple.serving_description
            if servings == 1.0
            else f"{servings:g}x ({staple.serving_description})"
        )
        return FoodLookupResult(
            query=query,
            match_type="staple",
            candidates=[
                FoodCandidate(
                    name=staple.name,
                    source="staple",
                    staple_id=staple.id,
                    serving_description=serving_desc,
                    calories=scaled.calories,
                    protein_g=scaled.protein_g,
                    carbs_g=scaled.carbs_g,
                    fat_g=scaled.fat_g,
                    verified=staple.verified,
                )
            ],
        )

    # 2. Fallback: USDA FoodData Central (SR Legacy per-100g scaled deterministically).
    search_fn = usda_search_fn or usda_fdc.search_foods
    usda_matches = search_fn(query, limit)
    if not usda_matches:
        return FoodLookupResult(query=query, match_type="none", candidates=[])

    candidates: list[FoodCandidate] = []
    for match in usda_matches:
        scaled = scale_per_100g(match, quantity_g)
        data_type = match.get("data_type", "SR Legacy")
        candidates.append(
            FoodCandidate(
                name=match["description"],
                source="usda",
                fdc_id=match.get("fdc_id"),
                serving_description=f"{quantity_g:g}g (USDA {data_type})",
                calories=scaled.calories,
                protein_g=scaled.protein_g,
                carbs_g=scaled.carbs_g,
                fat_g=scaled.fat_g,
                verified=True,
            )
        )
    return FoodLookupResult(query=query, match_type="usda", candidates=candidates)
