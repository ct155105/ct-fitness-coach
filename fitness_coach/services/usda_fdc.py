"""USDA FoodData Central API client — authoritative per-100g nutrient lookups.

Plain HTTP client, zero ADK imports. Uses the proven two-step SR Legacy lookup:
`/foods/search` finds matching fdcIds, then `/food/{fdcId}` reliably retrieves
complete Energy/Protein/Fat/Carbohydrate values per 100g.
"""

from __future__ import annotations

from typing import Any

import httpx

from fitness_coach import config

_BASE_URL = "https://api.nal.usda.gov/fdc/v1"

# USDA standard nutrient numbers for the four tracked macros (per 100g).
_NUTRIENT_NUMBERS = {
    "208": "calories",
    "203": "protein_g",
    "204": "fat_g",
    "205": "carbs_g",
}


def _extract_macros_from_food(food: dict[str, Any]) -> dict[str, float]:
    macros = {"calories": 0.0, "protein_g": 0.0, "carbs_g": 0.0, "fat_g": 0.0}
    for nutrient in food.get("foodNutrients", []):
        # Detail endpoint nests `nutrient.number`; search endpoint uses `nutrientNumber`.
        number = str(
            nutrient.get("nutrient", {}).get("number")
            or nutrient.get("nutrientNumber")
            or ""
        )
        key = _NUTRIENT_NUMBERS.get(number)
        if key is not None:
            amount = nutrient.get("amount")
            if amount is None:
                amount = nutrient.get("value")
            macros[key] = round(float(amount or 0.0), 1)
    return macros


def search_foods(query: str, limit: int = 3) -> list[dict[str, Any]]:
    """Searches USDA FoodData Central (SR Legacy) and returns per-100g candidates."""
    if not config.USDA_API_KEY:
        raise RuntimeError(
            "USDA_API_KEY is not set. Add it to fitness_coach/.env or the environment."
        )

    search_response = httpx.get(
        f"{_BASE_URL}/foods/search",
        params={
            "api_key": config.USDA_API_KEY,
            "query": query,
            "dataType": "SR Legacy",
            "pageSize": max(1, min(limit, 5)),
        },
        timeout=10.0,
    )
    search_response.raise_for_status()
    foods = search_response.json().get("foods", [])
    if not foods:
        return []

    results: list[dict[str, Any]] = []
    for item in foods[:limit]:
        fdc_id = item["fdcId"]
        detail_response = httpx.get(
            f"{_BASE_URL}/food/{fdc_id}",
            params={"api_key": config.USDA_API_KEY},
            timeout=10.0,
        )
        detail_response.raise_for_status()
        detail = detail_response.json()
        macros = _extract_macros_from_food(detail)
        results.append(
            {
                "fdc_id": fdc_id,
                "description": detail.get("description", item.get("description", query)),
                **macros,
            }
        )
    return results


def search_food(query: str) -> dict[str, Any] | None:
    """Convenience wrapper returning the single best SR Legacy match or None."""
    matches = search_foods(query, limit=1)
    return matches[0] if matches else None
