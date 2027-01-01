"""Unit tests for the unified FastAPI REST + MCP + Chat boundary."""

from __future__ import annotations

from fastapi.testclient import TestClient

from fitness_coach.api import create_api_app
from fitness_coach.services.ledger import InMemoryLedgerStore, LedgerService


def _make_client(token: str = "test-secret") -> TestClient:
    ledger = LedgerService(store=InMemoryLedgerStore())

    async def fake_chat(req):
        return (
            req.session_id or "sess_1",
            "Prepared a photo estimate for your salmon plate.",
            [
                {
                    "type": "photo_confirm",
                    "name": "Grilled Salmon & Rice",
                    "items": [],
                    "calories": 610.0,
                    "protein_g": 46.0,
                    "carbs_g": 54.0,
                    "fat_g": 22.0,
                    "scale_options": [0.75, 1.0, 1.25],
                }
            ],
        )

    async def fake_transcribe(req):
        return "Log two hard-boiled eggs and a homemade mocha latte"

    app = create_api_app(
        ledger=ledger,
        auth_token=token,
        chat_executor=fake_chat,
        transcribe_executor=fake_transcribe,
    )
    return TestClient(app)


def test_health_is_public_and_api_enforces_bearer_auth() -> None:
    client = _make_client("secret123")
    assert client.get("/health").status_code == 200
    assert client.get("/api/today").status_code == 401
    assert (
        client.get("/api/today", headers={"Authorization": "Bearer secret123"}).status_code
        == 200
    )


def test_end_to_end_mobile_rest_flow_and_chat_cards() -> None:
    client = _make_client("tok")
    headers = {"Authorization": "Bearer tok"}

    # 1. Load Today (auto-seeds starter staples)
    today = client.get("/api/today?date=2026-12-31", headers=headers)
    assert today.status_code == 200
    data = today.json()
    assert len(data["staples"]) == 3
    assert data["summary"]["consumed"]["calories"] == 0.0

    # 2. 1-tap staple log
    logged = client.post(
        "/api/staples/whey_protein_shake/log",
        json={"log_date": "2026-12-31"},
        headers=headers,
    )
    assert logged.status_code == 200
    assert logged.json()["summary"]["consumed"]["protein_g"] == 48.0

    # 3. Chat returns typed Generative UI card
    chat = client.post(
        "/api/chat",
        json={"message": "What about this plate?", "log_date": "2026-12-31"},
        headers=headers,
    )
    assert chat.status_code == 200
    assert chat.json()["cards"][0]["type"] == "photo_confirm"

    # 4. Confirm photo card at 1.25x scale via deterministic Layer 1 endpoint
    confirmed = client.post(
        "/api/meals/confirm",
        json={
            "name": "Grilled Salmon & Rice",
            "calories": 610.0,
            "protein_g": 46.0,
            "carbs_g": 54.0,
            "fat_g": 22.0,
            "scale": 1.25,
            "log_date": "2026-12-31",
        },
        headers=headers,
    )
    assert confirmed.status_code == 200
    assert confirmed.json()["meal"]["calories"] == 762.5
    assert confirmed.json()["summary"]["consumed"]["calories"] == 1002.5

    # 5. Undo last meal leaves only the whey shake
    undone = client.post("/api/meals/undo-last?date=2026-12-31", headers=headers)
    assert undone.status_code == 200
    assert undone.json()["summary"]["consumed"]["calories"] == 240.0
    assert undone.json()["summary"]["meal_count"] == 1

    # 6. Log weight & phase update
    w = client.post(
        "/api/weight",
        json={"weight_lb": 198.2, "log_date": "2026-12-31"},
        headers=headers,
    )
    assert w.status_code == 200
    assert w.json()["summary"]["weight_lb"] == 198.2

    act = client.post(
        "/api/activity",
        json={"calories_burned": 3100.0, "phase": "cut", "log_date": "2026-12-31"},
        headers=headers,
    )
    assert act.status_code == 200
    assert act.json()["summary"]["effective_calorie_target"] == 2600.0


def test_mcp_dual_content_and_structured_content_cards_are_deduped() -> None:
    import json
    from fitness_coach.api import _extract_event_reply_and_cards

    card = {"type": "macro_snapshot", "summary": {"date": "2026-12-31"}}
    payload = {"status": "success", "ui_card": card}
    mcp_event = {
        "content": {
            "parts": [
                {
                    "function_response": {
                        "name": "get_today_summary",
                        "response": {
                            "content": [{"type": "text", "text": json.dumps(payload)}],
                            "structuredContent": payload,
                        },
                    }
                }
            ]
        }
    }
    _, cards = _extract_event_reply_and_cards(mcp_event)
    assert cards == [card]


def test_transcribe_endpoint_requires_auth_and_returns_text() -> None:
    client = _make_client("tok")
    unauth = client.post("/api/transcribe", json={"audio_base64": "YWJj"})
    assert unauth.status_code == 401

    resp = client.post(
        "/api/transcribe",
        json={"audio_base64": "YWJj", "mime_type": "audio/m4a"},
        headers={"Authorization": "Bearer tok"},
    )
    assert resp.status_code == 200
    assert resp.json()["text"] == "Log two hard-boiled eggs and a homemade mocha latte"


def test_chat_request_accepts_multiple_staged_images() -> None:
    from fitness_coach.api import ChatRequest

    req = ChatRequest(
        message="Northstar Cafe salmon bowl + side salad",
        images=[
            {"base64": "YWJj", "mime_type": "image/jpeg"},
            {"base64": "ZGVm", "mime_type": "image/jpeg"},
        ],
    )
    imgs = req.normalized_images()
    assert len(imgs) == 2
    assert imgs[0].base64 == "YWJj"
    assert imgs[1].base64 == "ZGVm"


def test_delete_staple_and_log_customized_composite_staple() -> None:
    client = _make_client("tok")
    headers = {"Authorization": "Bearer tok"}

    # Seed & then delete dummy mocha staple
    today = client.get("/api/today?date=2026-12-31", headers=headers)
    assert len(today.json()["staples"]) == 3

    del_resp = client.delete("/api/staples/homemade_mocha_latte", headers=headers)
    assert del_resp.status_code == 200
    assert del_resp.json()["removed"]["id"] == "homemade_mocha_latte"
    assert len(del_resp.json()["staples"]) == 2

    # Save a composite staple and log a customized version via REST
    upsert = client.post(
        "/api/staples",
        json={
            "id": "morning_shake",
            "name": "Morning Shake",
            "aliases": ["shake"],
            "serving_description": "1 shake",
            "components": [
                {
                    "name": "ON Whey",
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
                    "unit": "banana",
                    "calories": 105.0,
                    "protein_g": 1.3,
                    "carbs_g": 27.0,
                    "fat_g": 0.4,
                    "source": "usda",
                },
            ],
        },
        headers=headers,
    )
    assert upsert.status_code == 200
    assert upsert.json()["staple"]["calories"] == 345.0

    logged = client.post(
        "/api/staples/morning_shake/log",
        json={
            "log_date": "2026-12-31",
            "components": [
                {
                    "name": "ON Whey",
                    "quantity": 1.0,
                    "unit": "scoop",
                    "calories": 120.0,
                    "protein_g": 24.0,
                    "carbs_g": 3.0,
                    "fat_g": 1.5,
                    "source": "staple",
                },
                {
                    "name": "Banana",
                    "quantity": 0.5,
                    "unit": "banana",
                    "calories": 52.5,
                    "protein_g": 0.7,
                    "carbs_g": 13.5,
                    "fat_g": 0.2,
                    "source": "usda",
                },
            ],
        },
        headers=headers,
    )
    assert logged.status_code == 200
    assert logged.json()["meal"]["calories"] == 172.5
    assert len(logged.json()["meal"]["components"]) == 2


def test_workout_update_and_delete_endpoints() -> None:
    client = _make_client("tok")
    headers = {"Authorization": "Bearer tok"}

    created = client.post(
        "/api/workouts",
        json={
            "title": "Arms",
            "log_date": "2027-01-01",
            "exercises": [
                {
                    "name": "Arm Curls",
                    "sets": [{"reps": 8, "weight_lb": 35.0}],
                }
            ],
        },
        headers=headers,
    )
    assert created.status_code == 200
    wid = created.json()["workout"]["id"]

    updated = client.patch(
        f"/api/workouts/{wid}",
        json={
            "title": "Arms (Updated)",
            "exercises": [
                {
                    "name": "Arm Curls",
                    "sets": [
                        {"reps": 8, "weight_lb": 35.0},
                        {"reps": 6, "weight_lb": 40.0},
                    ],
                }
            ],
        },
        headers=headers,
    )
    assert updated.status_code == 200
    assert updated.json()["workout"]["title"] == "Arms (Updated)"
    assert len(updated.json()["workout"]["exercises"][0]["sets"]) == 2

    deleted = client.delete(f"/api/workouts/{wid}", headers=headers)
    assert deleted.status_code == 200
    assert deleted.json()["removed"]["id"] == wid
    assert deleted.json()["workouts"] == []
