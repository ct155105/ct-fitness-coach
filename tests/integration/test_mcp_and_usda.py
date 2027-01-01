"""Live integration tests for USDA FoodData Central and Streamable HTTP MCP."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from fitness_coach import config
from fitness_coach.api import create_api_app
from fitness_coach.services import usda_fdc
from fitness_coach.services.ledger import InMemoryLedgerStore, LedgerService


@pytest.mark.integration
def test_live_usda_sr_legacy_lookup() -> None:
    if not config.USDA_API_KEY:
        pytest.skip("USDA_API_KEY is not configured")
    results = usda_fdc.search_foods("chicken breast", limit=3)
    assert len(results) >= 1
    first = results[0]
    assert first["description"]
    assert first["data_type"] == "SR Legacy"
    assert first["calories"] > 0
    assert first["protein_g"] > 0


@pytest.mark.integration
def test_live_usda_branded_fallback_for_optimum_nutrition() -> None:
    if not config.USDA_API_KEY:
        pytest.skip("USDA_API_KEY is not configured")
    results = usda_fdc.search_foods("Optimum Nutrition Gold Standard Whey", limit=3)
    assert len(results) >= 1
    assert results[0]["data_type"] == "Branded"
    assert "optimum nutrition" in results[0]["description"].lower()


@pytest.mark.integration
def test_mcp_streamable_http_tools_list_and_call() -> None:
    ledger = LedgerService(store=InMemoryLedgerStore())
    ledger.list_staples(seed_if_empty=True)
    app = create_api_app(ledger=ledger, auth_token="mcp-test-token")

    with TestClient(app) as client:
        headers = {
            "Authorization": "Bearer mcp-test-token",
            "Accept": "application/json, text/event-stream",
            "Content-Type": "application/json",
        }
        # 1. MCP tools/list
        list_resp = client.post(
            "/mcp/",
            headers=headers,
            json={"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}},
        )
        assert list_resp.status_code == 200
        tools = list_resp.json()["result"]["tools"]
        tool_names = {t["name"] for t in tools}
        assert {
            "lookup_food",
            "log_meal",
            "propose_photo_meal",
            "edit_last_entry",
            "undo_last_entry",
            "log_weight",
            "log_workout",
            "delete_workout",
            "get_today_summary",
            "list_staples",
            "save_staple",
            "delete_staple",
        }.issubset(tool_names)

        # 2. MCP tools/call -> lookup_food hits staple with zero USDA call
        call_resp = client.post(
            "/mcp/",
            headers=headers,
            json={
                "jsonrpc": "2.0",
                "id": 2,
                "method": "tools/call",
                "params": {
                    "name": "lookup_food",
                    "arguments": {"query": "whey shake"},
                },
            },
        )
        assert call_resp.status_code == 200
        body = call_resp.json()
        assert "whey_protein_shake" in str(body)
