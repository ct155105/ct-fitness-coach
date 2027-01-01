"""Streamable HTTP MCP server exposing Layer 1 & Layer 2 deterministic tools.

Mounted at `/mcp` inside `fitness_coach/api.py` (Cloud Run) and also runnable
locally on `http://127.0.0.1:8000/mcp`. Both Vertex AI Agent Runtime (including
Agent Runtime Playground) and local `adk web` call these exact tools via ADK's
`McpToolset`.
"""

from __future__ import annotations

from typing import Any, Callable, Literal

from mcp.server.mcpserver import MCPServer
from mcp.server.transport_security import TransportSecuritySettings

from fitness_coach.models import MacroTotals, MealComponent, StapleItem
from fitness_coach.services.ledger import LedgerService
from fitness_coach.services.nutrition_lookup import lookup_food as layer2_lookup_food
from fitness_coach.services.nutrition_math import scale_macros, sum_macros
from fitness_coach.ui_cards import (
    MacroSnapshotCard,
    MealLoggedCard,
    MealOptionItem,
    MealOptionsCard,
    PhotoConfirmCard,
    PhotoItemBreakdown,
    WorkoutLoggedCard,
)


class FitnessToolHandlers:
    """Pure Python implementations backing every MCP tool (100% unit-testable)."""

    def __init__(
        self,
        ledger: LedgerService | None = None,
        usda_search_fn: Callable[[str, int], list[dict[str, Any]]] | None = None,
    ) -> None:
        self.ledger = ledger or LedgerService()
        self.usda_search_fn = usda_search_fn

    def _resolve_items(
        self, items: list[dict[str, Any]]
    ) -> tuple[
        list[PhotoItemBreakdown],
        list[MealComponent],
        MacroTotals,
        Literal["staple", "usda", "manual"],
        str | None,
    ]:
        """Resolves staples (flat or composite with per-ingredient overrides) and sums macros deterministically."""
        resolved: list[PhotoItemBreakdown] = []
        components: list[MealComponent] = []
        macro_list: list[MacroTotals] = []
        sources: set[str] = set()
        single_staple_id: str | None = None

        for raw in items:
            staple_id = raw.get("staple_id")
            if staple_id:
                staple = self.ledger.store.get_staple(staple_id)
                if staple is None:
                    raise ValueError(f"Unknown staple_id '{staple_id}'.")
                mult = float(raw.get("servings", 1.0))
                overrides_raw = raw.get("component_overrides") or {}
                overrides = {
                    str(k).strip().lower(): float(v)
                    for k, v in overrides_raw.items()
                }

                if staple.components:
                    for comp in staple.components:
                        comp_scale = mult
                        new_qty = round(comp.quantity * mult, 2)
                        comp_name_lower = comp.name.lower()
                        for ov_key, ov_qty in overrides.items():
                            if ov_key in comp_name_lower or comp_name_lower in ov_key:
                                new_qty = round(ov_qty, 2)
                                comp_scale = (
                                    ov_qty / comp.quantity
                                    if comp.quantity > 0
                                    else 0.0
                                )
                                break
                        if new_qty <= 0 or comp_scale <= 0:
                            continue
                        scaled_comp = scale_macros(
                            MacroTotals(
                                calories=comp.calories,
                                protein_g=comp.protein_g,
                                carbs_g=comp.carbs_g,
                                fat_g=comp.fat_g,
                            ),
                            comp_scale,
                        )
                        mc = MealComponent(
                            name=comp.name,
                            quantity=new_qty,
                            unit=comp.unit,
                            calories=scaled_comp.calories,
                            protein_g=scaled_comp.protein_g,
                            carbs_g=scaled_comp.carbs_g,
                            fat_g=scaled_comp.fat_g,
                            source=comp.source,
                            staple_id=comp.staple_id,
                        )
                        components.append(mc)
                        resolved.append(
                            PhotoItemBreakdown(
                                name=f"{mc.quantity:g} {mc.unit} {mc.name}",
                                calories=mc.calories,
                                protein_g=mc.protein_g,
                                carbs_g=mc.carbs_g,
                                fat_g=mc.fat_g,
                                source=mc.source,
                            )
                        )
                        macro_list.append(scaled_comp)
                        sources.add("staple")
                else:
                    scaled = scale_macros(
                        MacroTotals(
                            calories=staple.calories,
                            protein_g=staple.protein_g,
                            carbs_g=staple.carbs_g,
                            fat_g=staple.fat_g,
                        ),
                        mult,
                    )
                    item_name = (
                        staple.name if mult == 1.0 else f"{staple.name} ({mult:g}x)"
                    )
                    resolved.append(
                        PhotoItemBreakdown(
                            name=item_name,
                            calories=scaled.calories,
                            protein_g=scaled.protein_g,
                            carbs_g=scaled.carbs_g,
                            fat_g=scaled.fat_g,
                            source="staple",
                        )
                    )
                    components.append(
                        MealComponent(
                            name=staple.name,
                            quantity=mult,
                            unit=str(raw.get("unit") or staple.serving_description),
                            calories=scaled.calories,
                            protein_g=scaled.protein_g,
                            carbs_g=scaled.carbs_g,
                            fat_g=scaled.fat_g,
                            source="staple",
                            staple_id=staple.id,
                        )
                    )
                    macro_list.append(scaled)
                    sources.add("staple")
                single_staple_id = staple.id if len(items) == 1 else None
            else:
                src = raw.get("source", "usda")
                if src not in ("staple", "usda", "manual"):
                    src = "manual"
                totals = MacroTotals(
                    calories=float(raw["calories"]),
                    protein_g=float(raw["protein_g"]),
                    carbs_g=float(raw["carbs_g"]),
                    fat_g=float(raw["fat_g"]),
                )
                qty = float(raw.get("quantity", 1.0))
                unit = str(raw.get("unit", "serving"))
                resolved.append(
                    PhotoItemBreakdown(
                        name=str(raw["name"]),
                        calories=totals.calories,
                        protein_g=totals.protein_g,
                        carbs_g=totals.carbs_g,
                        fat_g=totals.fat_g,
                        source=src,
                    )
                )
                components.append(
                    MealComponent(
                        name=str(raw["name"]),
                        quantity=qty,
                        unit=unit,
                        calories=totals.calories,
                        protein_g=totals.protein_g,
                        carbs_g=totals.carbs_g,
                        fat_g=totals.fat_g,
                        source=src,
                    )
                )
                macro_list.append(totals)
                sources.add(src)

        grand_total = sum_macros(macro_list)
        if sources == {"staple"}:
            overall_source: Literal["staple", "usda", "manual"] = "staple"
        elif "manual" in sources:
            overall_source = "manual"
        else:
            overall_source = "usda"

        return resolved, components, grand_total, overall_source, single_staple_id

    def lookup_food(
        self,
        query: str,
        quantity_g: float = 100.0,
        servings: float = 1.0,
    ) -> dict[str, Any]:
        """Looks up macros checking Firestore staples first, then USDA FoodData Central.

        NEVER guess macros when a staple or USDA match exists. Always call this
        before logging new foods.
        """
        try:
            result = layer2_lookup_food(
                query=query,
                ledger=self.ledger,
                quantity_g=quantity_g,
                servings=servings,
                usda_search_fn=self.usda_search_fn,
            )
        except Exception as exc:
            return {"status": "error", "message": f"Food lookup failed: {exc}"}

        payload: dict[str, Any] = {
            "status": "success",
            "query": result.query,
            "match_type": result.match_type,
            "candidates": [c.model_dump() for c in result.candidates],
        }
        if len(result.candidates) > 1:
            card = MealOptionsCard(
                title=f"Pick the closest match for '{query}'",
                query=query,
                options=[
                    MealOptionItem(
                        name=c.name,
                        serving_description=c.serving_description,
                        calories=c.calories,
                        protein_g=c.protein_g,
                        carbs_g=c.carbs_g,
                        fat_g=c.fat_g,
                        source=c.source,
                        staple_id=c.staple_id,
                        verified=c.verified,
                    )
                    for c in result.candidates
                ],
            )
            payload["ui_card"] = card.model_dump()
        return payload

    def log_meal(
        self,
        name: str,
        items: list[dict[str, Any]],
        log_date: str | None = None,
        notes: str | None = None,
    ) -> dict[str, Any]:
        """Logs a meal by summing all item macros deterministically in Python.

        Pass each component item in `items` (either `{"staple_id": "...", "servings": 1.0}`
        or `{"name": "...", "calories": ..., "protein_g": ..., "carbs_g": ..., "fat_g": ..., "source": "usda"|"manual"}`).
        Never add item macros mentally before calling this tool.
        """
        if not items:
            return {"status": "error", "message": "items must contain at least one item."}
        try:
            _, components, total, source, staple_id = self._resolve_items(items)
            stored_components = components if len(components) > 1 else []
            _, meal, summary = self.ledger.log_meal_entry(
                name=name,
                calories=total.calories,
                protein_g=total.protein_g,
                carbs_g=total.carbs_g,
                fat_g=total.fat_g,
                source=source,
                staple_id=staple_id,
                components=stored_components,
                notes=notes,
                log_date=log_date,
            )
        except Exception as exc:
            return {"status": "error", "message": f"Failed to log meal: {exc}"}

        card = MealLoggedCard(meal=meal, summary=summary, can_undo=True)
        return {
            "status": "success",
            "message": (
                f"Logged '{meal.name}' ({meal.calories} kcal, {meal.protein_g}g protein). "
                f"Remaining today: {summary.remaining_calories} kcal, "
                f"{summary.remaining_protein_min}g min protein."
            ),
            "meal": meal.model_dump(),
            "summary": summary.model_dump(),
            "ui_card": card.model_dump(),
        }

    def propose_photo_meal(
        self,
        name: str,
        items: list[dict[str, Any]],
        notes: str | None = None,
    ) -> dict[str, Any]:
        """Prepares a Hybrid Confirmation card for a meal photo WITHOUT logging yet.

        Use this for meal photos so the user can adjust portions (0.75x/1x/1.25x),
        tap Log Meal, or tap Just Strategize without polluting today's ledger.
        """
        if not items:
            return {"status": "error", "message": "items must contain at least one item."}
        try:
            resolved, _, total, _, _ = self._resolve_items(items)
        except Exception as exc:
            return {"status": "error", "message": f"Failed to prepare proposal: {exc}"}

        card = PhotoConfirmCard(
            name=name,
            items=resolved,
            calories=total.calories,
            protein_g=total.protein_g,
            carbs_g=total.carbs_g,
            fat_g=total.fat_g,
            notes=notes,
        )
        return {
            "status": "proposed",
            "message": (
                f"Prepared estimate for '{name}' ({total.calories} kcal, "
                f"{total.protein_g}g protein). Awaiting confirmation."
            ),
            "ui_card": card.model_dump(),
        }

    def edit_last_entry(
        self,
        entry_type: Literal["meal", "workout"] = "meal",
        log_date: str | None = None,
        name: str | None = None,
        calories: float | None = None,
        protein_g: float | None = None,
        carbs_g: float | None = None,
        fat_g: float | None = None,
        title: str | None = None,
        duration_min: int | None = None,
        notes: str | None = None,
    ) -> dict[str, Any]:
        """Edits the most recently logged meal or workout entry in 5 seconds."""
        try:
            if entry_type == "meal":
                _, meal, summary = self.ledger.edit_last_meal(
                    log_date=log_date,
                    name=name,
                    calories=calories,
                    protein_g=protein_g,
                    carbs_g=carbs_g,
                    fat_g=fat_g,
                    notes=notes,
                )
                card = MealLoggedCard(meal=meal, summary=summary, can_undo=True)
                return {
                    "status": "success",
                    "message": f"Updated last meal to '{meal.name}' ({meal.calories} kcal, {meal.protein_g}g protein).",
                    "meal": meal.model_dump(),
                    "summary": summary.model_dump(),
                    "ui_card": card.model_dump(),
                }
            workout = self.ledger.edit_last_workout(
                title=title or name,
                duration_min=duration_min,
                notes=notes,
            )
            card = WorkoutLoggedCard(workout=workout, can_undo=True)
            return {
                "status": "success",
                "message": f"Updated last workout '{workout.title}'.",
                "workout": workout.model_dump(),
                "ui_card": card.model_dump(),
            }
        except Exception as exc:
            return {"status": "error", "message": f"Failed to edit last {entry_type}: {exc}"}

    def undo_last_entry(
        self,
        entry_type: Literal["meal", "workout"] = "meal",
        log_date: str | None = None,
    ) -> dict[str, Any]:
        """Undoes (removes) the most recently logged meal or workout cleanly."""
        try:
            if entry_type == "meal":
                _, removed, summary = self.ledger.undo_last_meal(log_date=log_date)
                if removed is None:
                    return {"status": "error", "message": "No meals to undo for that date."}
                return {
                    "status": "success",
                    "message": f"Removed '{removed.name}' ({removed.calories} kcal).",
                    "removed": removed.model_dump(),
                    "summary": summary.model_dump(),
                    "ui_card": MacroSnapshotCard(summary=summary).model_dump(),
                }
            removed_w = self.ledger.undo_last_workout()
            if removed_w is None:
                return {"status": "error", "message": "No workouts to undo."}
            return {
                "status": "success",
                "message": f"Removed workout '{removed_w.title}'.",
                "removed": removed_w.model_dump(),
            }
        except Exception as exc:
            return {"status": "error", "message": f"Failed to undo last {entry_type}: {exc}"}

    def log_weight(
        self,
        weight_lb: float,
        note: str | None = None,
        log_date: str | None = None,
    ) -> dict[str, Any]:
        """Logs daily body weight in pounds on today's DailyLog."""
        try:
            _, summary = self.ledger.log_weight(
                weight_lb=weight_lb, note=note, log_date=log_date
            )
        except Exception as exc:
            return {"status": "error", "message": f"Failed to log weight: {exc}"}
        return {
            "status": "success",
            "message": f"Logged morning weight: {summary.weight_lb} lb for {summary.date}.",
            "summary": summary.model_dump(),
            "ui_card": MacroSnapshotCard(summary=summary).model_dump(),
        }

    def log_workout(
        self,
        title: str,
        exercises: list[dict[str, Any]],
        location: str = "Life Time",
        duration_min: int | None = None,
        calories_burned: float | None = None,
        notes: str | None = None,
        log_date: str | None = None,
    ) -> dict[str, Any]:
        """Logs a Life Time strength-training session with exercises, sets, reps, and weights."""
        try:
            workout = self.ledger.log_workout(
                title=title,
                exercises=exercises,
                location=location,
                duration_min=duration_min,
                calories_burned=calories_burned,
                notes=notes,
                log_date=log_date,
            )
        except Exception as exc:
            return {"status": "error", "message": f"Failed to log workout: {exc}"}
        card = WorkoutLoggedCard(workout=workout, can_undo=True)
        return {
            "status": "success",
            "message": f"Logged workout '{workout.title}' ({len(workout.exercises)} exercises) at {workout.location}.",
            "workout": workout.model_dump(),
            "ui_card": card.model_dump(),
        }

    def get_today_summary(self, log_date: str | None = None) -> dict[str, Any]:
        """Fetches exact deterministic consumed macros, targets, and remaining budgets."""
        try:
            log, summary = self.ledger.get_daily_summary(log_date=log_date)
        except Exception as exc:
            return {"status": "error", "message": f"Failed to fetch summary: {exc}"}
        return {
            "status": "success",
            "summary": summary.model_dump(),
            "meals": [m.model_dump() for m in log.meals],
            "ui_card": MacroSnapshotCard(summary=summary).model_dump(),
        }

    def list_staples(self) -> dict[str, Any]:
        """Lists all saved staples in Firestore (including composite recipe ingredients)."""
        try:
            staples = self.ledger.list_staples(seed_if_empty=False)
        except Exception as exc:
            return {"status": "error", "message": f"Failed to list staples: {exc}"}
        return {
            "status": "success",
            "count": len(staples),
            "staples": [s.model_dump() for s in staples],
        }

    def save_staple(
        self,
        staple_id: str,
        name: str,
        serving_description: str,
        calories: float = 0.0,
        protein_g: float = 0.0,
        carbs_g: float = 0.0,
        fat_g: float = 0.0,
        aliases: list[str] | None = None,
        components: list[dict[str, Any]] | None = None,
        notes: str | None = None,
        verified: bool = True,
    ) -> dict[str, Any]:
        """Creates or updates a verified recurring staple (flat brand OR composite recipe).

        For a composite meal/shake (e.g. Protein Shake with whey + banana + milk),
        pass `components` with each ingredient's `name`, `quantity`, `unit`, and macros;
        Layer 1 Python deterministically sums the parent staple macros.
        """
        try:
            parsed_components = [
                MealComponent.model_validate(c) for c in (components or [])
            ]
            staple = StapleItem(
                id=staple_id,
                name=name,
                aliases=aliases or [],
                serving_description=serving_description,
                calories=calories,
                protein_g=protein_g,
                carbs_g=carbs_g,
                fat_g=fat_g,
                components=parsed_components,
                verified=verified,
                notes=notes,
            )
            saved = self.ledger.save_staple(staple)
        except Exception as exc:
            return {"status": "error", "message": f"Failed to save staple: {exc}"}
        return {
            "status": "success",
            "message": (
                f"Saved verified staple '{saved.name}' ({saved.id}): "
                f"{saved.calories} kcal, {saved.protein_g}g P, "
                f"{saved.carbs_g}g C, {saved.fat_g}g F per {saved.serving_description}"
                + (
                    f" ({len(saved.components)} ingredients)"
                    if saved.components
                    else ""
                )
                + "."
            ),
            "staple": saved.model_dump(),
        }

    def delete_staple(self, staple_id: str) -> dict[str, Any]:
        """Permanently deletes a staple from Firestore `staples` by its `staple_id`."""
        try:
            removed = self.ledger.delete_staple(staple_id)
        except Exception as exc:
            return {"status": "error", "message": f"Failed to delete staple: {exc}"}
        if removed is None:
            return {"status": "error", "message": f"Staple '{staple_id}' not found."}
        return {
            "status": "success",
            "message": f"Deleted staple '{removed.name}' ({removed.id}).",
            "removed": removed.model_dump(),
        }

    def delete_workout(self, workout_id: str) -> dict[str, Any]:
        """Permanently deletes a logged workout session by its workout_id."""
        try:
            removed = self.ledger.delete_workout(workout_id)
        except Exception as exc:
            return {"status": "error", "message": f"Failed to delete workout: {exc}"}
        if removed is None:
            return {"status": "error", "message": f"Workout '{workout_id}' not found."}
        return {
            "status": "success",
            "message": f"Deleted workout '{removed.title}' ({removed.date}).",
            "removed": removed.model_dump(),
        }

    def as_adk_tools(self) -> list[Callable[..., dict[str, Any]]]:
        """Returns bound tool functions for direct in-process ADK testing."""
        return [
            self.lookup_food,
            self.log_meal,
            self.propose_photo_meal,
            self.edit_last_entry,
            self.undo_last_entry,
            self.log_weight,
            self.log_workout,
            self.delete_workout,
            self.get_today_summary,
            self.list_staples,
            self.save_staple,
            self.delete_staple,
        ]


def create_mcp_server(handlers: FitnessToolHandlers | None = None) -> MCPServer:
    """Builds the stateless Streamable HTTP MCPServer mounted at `/mcp`."""
    h = handlers or FitnessToolHandlers()
    mcp = MCPServer(name="ct-fitness-coach-mcp")

    @mcp.tool()
    def lookup_food(query: str, quantity_g: float = 100.0, servings: float = 1.0) -> dict[str, Any]:
        """Look up food macros checking verified Firestore staples first, then USDA FoodData Central."""
        return h.lookup_food(query=query, quantity_g=quantity_g, servings=servings)

    @mcp.tool()
    def log_meal(
        name: str,
        items: list[dict[str, Any]],
        log_date: str | None = None,
        notes: str | None = None,
    ) -> dict[str, Any]:
        """Log a meal by summing item macros deterministically in Python and saving to Firestore."""
        return h.log_meal(name=name, items=items, log_date=log_date, notes=notes)

    @mcp.tool()
    def propose_photo_meal(
        name: str,
        items: list[dict[str, Any]],
        notes: str | None = None,
    ) -> dict[str, Any]:
        """Prepare a PhotoConfirmCard estimate for a meal photo without writing to Firestore yet."""
        return h.propose_photo_meal(name=name, items=items, notes=notes)

    @mcp.tool()
    def edit_last_entry(
        entry_type: Literal["meal", "workout"] = "meal",
        log_date: str | None = None,
        name: str | None = None,
        calories: float | None = None,
        protein_g: float | None = None,
        carbs_g: float | None = None,
        fat_g: float | None = None,
        title: str | None = None,
        duration_min: int | None = None,
        notes: str | None = None,
    ) -> dict[str, Any]:
        """Edit the most recently logged meal or workout entry."""
        return h.edit_last_entry(
            entry_type=entry_type,
            log_date=log_date,
            name=name,
            calories=calories,
            protein_g=protein_g,
            carbs_g=carbs_g,
            fat_g=fat_g,
            title=title,
            duration_min=duration_min,
            notes=notes,
        )

    @mcp.tool()
    def undo_last_entry(
        entry_type: Literal["meal", "workout"] = "meal",
        log_date: str | None = None,
    ) -> dict[str, Any]:
        """Undo (delete) the most recently logged meal or workout cleanly."""
        return h.undo_last_entry(entry_type=entry_type, log_date=log_date)

    @mcp.tool()
    def log_weight(
        weight_lb: float,
        note: str | None = None,
        log_date: str | None = None,
    ) -> dict[str, Any]:
        """Log daily body weight in pounds on today's DailyLog."""
        return h.log_weight(weight_lb=weight_lb, note=note, log_date=log_date)

    @mcp.tool()
    def log_workout(
        title: str,
        exercises: list[dict[str, Any]],
        location: str = "Life Time",
        duration_min: int | None = None,
        calories_burned: float | None = None,
        notes: str | None = None,
        log_date: str | None = None,
    ) -> dict[str, Any]:
        """Log a Life Time strength-training session with exercises, sets, reps, and weight_lb."""
        return h.log_workout(
            title=title,
            exercises=exercises,
            location=location,
            duration_min=duration_min,
            calories_burned=calories_burned,
            notes=notes,
            log_date=log_date,
        )

    @mcp.tool()
    def get_today_summary(log_date: str | None = None) -> dict[str, Any]:
        """Get today's exact consumed macros, effective calorie target, remaining budgets, and meals."""
        return h.get_today_summary(log_date=log_date)

    @mcp.tool()
    def list_staples() -> dict[str, Any]:
        """List all saved recurring staples and composite recipes in Firestore staples."""
        return h.list_staples()

    @mcp.tool()
    def save_staple(
        staple_id: str,
        name: str,
        serving_description: str,
        calories: float = 0.0,
        protein_g: float = 0.0,
        carbs_g: float = 0.0,
        fat_g: float = 0.0,
        aliases: list[str] | None = None,
        components: list[dict[str, Any]] | None = None,
        notes: str | None = None,
        verified: bool = True,
    ) -> dict[str, Any]:
        """Save or update a verified recurring staple (flat brand or composite recipe with `components`)."""
        return h.save_staple(
            staple_id=staple_id,
            name=name,
            serving_description=serving_description,
            calories=calories,
            protein_g=protein_g,
            carbs_g=carbs_g,
            fat_g=fat_g,
            aliases=aliases,
            components=components,
            notes=notes,
            verified=verified,
        )

    @mcp.tool()
    def delete_staple(staple_id: str) -> dict[str, Any]:
        """Permanently delete a saved staple from Firestore staples by its staple_id."""
        return h.delete_staple(staple_id=staple_id)

    @mcp.tool()
    def delete_workout(workout_id: str) -> dict[str, Any]:
        """Permanently delete a logged workout session by its workout_id."""
        return h.delete_workout(workout_id=workout_id)

    return mcp
