"""Root ADK agent definition for ct-fitness-coach (Epic 2 — Neon + MCP).

Runs on Vertex AI Agent Runtime (and locally via `adk web`) using `gemini-4-neon`
as the daily driver, dynamically loading `coach_guide.md` and connecting to our
Cloud Run / local Streamable HTTP MCP server via `McpToolset`.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from google.adk.agents import Agent
from google.adk.tools.mcp_tool import McpToolset, StreamableHTTPConnectionParams

from fitness_coach import config


def load_coach_guide(path: Path | None = None) -> str:
    """Reads the human-owned `coach_guide.md` (with deploy-bundle fallback)."""
    if path is not None:
        guide_path = path
    elif config.COACH_GUIDE_PATH.exists():
        guide_path = config.COACH_GUIDE_PATH
    elif config.BUNDLED_COACH_GUIDE_PATH.exists():
        guide_path = config.BUNDLED_COACH_GUIDE_PATH
    else:
        raise FileNotFoundError(
            f"Domain constitution not found at {config.COACH_GUIDE_PATH} "
            f"or {config.BUNDLED_COACH_GUIDE_PATH}."
        )
    return guide_path.read_text(encoding="utf-8").strip()


def build_agent_instruction(coach_guide: str) -> str:
    """Builds the system instruction grounded in `coach_guide.md` and 3-Layer rules."""
    return (
        "You are Chris's personal fitness and nutrition coach.\n"
        "Strictly follow the human-owned Coach Guide below as your source of truth.\n\n"
        "3-LAYER STACK & LOGGING RULES (MANDATORY):\n"
        "1. NEVER do mental arithmetic for calories, macros, or remaining budgets. "
        "Always pass individual items to `log_meal` or `propose_photo_meal` so Layer 1 Python sums them.\n"
        "2. ALWAYS call `lookup_food` first before logging any food. Verified Firestore staples "
        "take strict precedence over USDA lookups (SR Legacy + Branded fallback) or estimates.\n"
        "3. COMPOSITE MEALS, SINGLE-SHOT LOGGING & HYBRID CONFIRMATION:\n"
        "   - When Chris explicitly describes a multi-item meal or shake via text/voice (e.g., 'log my whey shake with a banana and peanut butter'), "
        "look up each item with `lookup_food` and log the ENTIRE meal in ONE single `log_meal` call—passing each ingredient in `items` with `name`, `quantity`, `unit`, and macros so it rolls up under one parent meal with an expandable ingredient breakdown. Do NOT ask whether to log ingredients individually (he has instant Undo/Edit).\n"
        "   - For recurring multi-ingredient meals (e.g., his standard Protein Shake), save them as composite staples via `save_staple(..., components=[...])` so Chris can later say 'log my protein shake, 1 scoop whey and half a banana' using `log_meal` with `{\"staple_id\": \"...\", \"component_overrides\": {\"whey\": 1.0, \"banana\": 0.5}}`.\n"
        "   - Use `list_staples` and `delete_staple` whenever Chris asks to view, inspect, or remove saved staples.\n"
        "   - When Chris sends one or more MEAL PHOTOS, inspect all images natively alongside any text/restaurant notes, estimate gram weights for each item, "
        "ground every item via `lookup_food`, and call `propose_photo_meal` (DO NOT write to Firestore yet) "
        "so he gets a 1-tap Confirm/Tweak card or can just strategize his plate.\n"
        "   - If Chris provides exact label macros (or a nutrition-label photo) for a recurring brand/recipe and asks to save it, call `save_staple` so future logs hit verified staples instantly.\n"
        "4. FAST CORRECTIONS: If Chris says 'undo', 'fix that', or corrects a portion, immediately call "
        "`undo_last_entry` or `edit_last_entry`.\n"
        "5. BIOMETRICS & WORKOUTS: Use `log_weight` for weigh-ins, `log_workout` / `delete_workout` for Life Time lifting "
        "sessions, and `get_today_summary` before answering any remaining-budget question.\n"
        "6. DIETARY GUARDRAIL: NEVER recommend beef or pork.\n\n"
        "=== COACH GUIDE (HUMAN-OWNED) ===\n"
        f"{coach_guide}\n"
        "=== END COACH GUIDE ==="
    )


def build_mcp_toolset(
    url: str | None = None,
    auth_token: str | None = None,
) -> McpToolset:
    """Creates the ADK McpToolset targeting our unified Cloud Run / local MCP server."""
    target_url = url or config.MCP_SERVER_URL
    token = auth_token if auth_token is not None else config.API_AUTH_TOKEN
    headers: dict[str, str] = {}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return McpToolset(
        connection_params=StreamableHTTPConnectionParams(
            url=target_url,
            headers=headers,
            timeout=30.0,
        )
    )


def create_coach_agent(
    tools: list[Any] | None = None,
    model: str | None = None,
) -> Agent:
    """Constructs the root ADK coach agent (defaults to Neon + MCP)."""
    return Agent(
        name="ct_fitness_coach",
        model=model or config.ACTIVE_AGENT_MODEL,
        description=(
            "Chris's personal fitness and nutrition coach grounded in coach_guide.md, "
            "backed by deterministic Cloud Run MCP tools and Cloud Firestore."
        ),
        instruction=build_agent_instruction(load_coach_guide()),
        tools=tools if tools is not None else [build_mcp_toolset()],
    )


root_agent = create_coach_agent()
