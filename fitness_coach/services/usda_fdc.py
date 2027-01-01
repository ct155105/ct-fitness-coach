"""USDA FoodData Central API client — authoritative per-100g nutrient lookups.

Plain HTTP client, zero ADK imports. Uses two-tier lookup:
  1. `SR Legacy` (reliable whole foods via `/foods/search` + `/food/{fdcId}`).
  2. Automatic fallback to `Branded` (packaged CPG foods) when `SR Legacy`
     returns no matches, preserving brand owner names and per-100g macros.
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


def _search_by_data_type(
    query: str, data_type: str, limit: int, fetch_detail: bool
) -> list[dict[str, Any]]:
    search_response = httpx.get(
        f"{_BASE_URL}/foods/search",
        params={
            "api_key": config.USDA_API_KEY,
            "query": query,
            "dataType": data_type,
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
        if fetch_detail:
            detail_response = httpx.get(
                f"{_BASE_URL}/food/{fdc_id}",
                params={"api_key": config.USDA_API_KEY},
                timeout=10.0,
            )
            detail_response.raise_for_status()
            source_obj = detail_response.json()
        else:
            source_obj = item

        macros = _extract_macros_from_food(source_obj)
        desc = source_obj.get("description", item.get("description", query))
        brand = item.get("brandOwner") or item.get("brandName")
        if brand and brand.lower() not in desc.lower():
            desc = f"{brand} — {desc}"

        entry: dict[str, Any] = {
            "fdc_id": fdc_id,
            "description": desc,
            "data_type": data_type,
            **macros,
        }
        if item.get("servingSize") and item.get("servingSizeUnit"):
            entry["serving_size"] = item["servingSize"]
            entry["serving_size_unit"] = item["servingSizeUnit"]
        results.append(entry)
    return results


def search_foods(
    query: str, limit: int = 3, include_branded_fallback: bool = True
) -> list[dict[str, Any]]:
    """Searches USDA FoodData Central (`SR Legacy` first, falling back to `Branded`)."""
    if not config.USDA_API_KEY:
        raise RuntimeError(
            "USDA_API_KEY is not set. Add it to fitness_coach/.env or the environment."
        )

    legacy = _search_by_data_type(
        query=query, data_type="SR Legacy", limit=limit, fetch_detail=True
    )
    if legacy:
        return legacy

    if include_branded_fallback:
        return _search_by_data_type(
            query=query, data_type="Branded", limit=limit, fetch_detail=False
        )
    return []


def search_food(query: str) -> dict[str, Any] | None:
    """Convenience wrapper returning the single best match or None."""
    matches = search_foods(query, limit=1)
    return matches[0] if matches else None
