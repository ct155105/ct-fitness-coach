"""Offline ADK agent boot verification tests (Epic 2 — Neon + McpToolset)."""

from __future__ import annotations

from google.adk.tools.mcp_tool import McpToolset

from fitness_coach import config
from fitness_coach.agent import load_coach_guide, root_agent


def test_coach_guide_loads_and_contains_core_constraints() -> None:
    guide = load_coach_guide()
    assert "500 kcal under total calories burned" in guide
    assert "2,600 kcal/day" in guide
    assert "180–200g/day" in guide
    assert "40–50g" in guide
    assert "No beef. No pork." in guide
    assert "Life Time" in guide
    assert "10,000 steps/day" in guide
    assert "grocery inventory" in guide


def test_root_agent_boots_with_neon_mcp_and_coach_guide() -> None:
    assert root_agent.name == "ct_fitness_coach"
    assert root_agent.model == config.ACTIVE_AGENT_MODEL == "gemini-4-neon"
    assert config.FAST_AGENT_MODEL == "gemini-helium"
    assert config.FACTORY_AGENT_MODEL == "gemini-4-carbon"

    assert len(root_agent.tools) == 1
    assert isinstance(root_agent.tools[0], McpToolset)

    instruction = root_agent.instruction
    assert isinstance(instruction, str)
    assert "No beef. No pork." in instruction
    assert "2,600 kcal/day" in instruction
    assert "propose_photo_meal" in instruction
    assert "lookup_food" in instruction
