"""Unified FastAPI + Streamable HTTP MCP Server for ct-fitness-coach.

Serves three clean responsibilities from one Cloud Run (or local dev) service:
    1. `/api/*`    — Fast deterministic REST endpoints for `mobile/` (zero LLM)
    2. `/mcp`      — Streamable HTTP MCP server called by Vertex AI Agent Runtime
    3. `/api/chat` — Thin chat proxy to Vertex AI Agent Runtime (or local ADK Runner)
"""

from __future__ import annotations

import base64
import json
import logging
import uuid
from contextlib import asynccontextmanager
from typing import Any, Literal

from fastapi import FastAPI, HTTPException, Query, Request

# Prevent httpx INFO logs from printing query-string API keys (e.g. USDA_API_KEY)
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from fitness_coach import config
from fitness_coach.models import MealComponent, StapleItem
from fitness_coach.services.ledger import LedgerService
from fitness_coach.mcp_server import (
    FitnessToolHandlers,
    TransportSecuritySettings,
    create_mcp_server,
)


# --- Request Models ---


class StapleLogRequest(BaseModel):
    multiplier: float = Field(default=1.0, gt=0.0)
    log_date: str | None = None
    notes: str | None = None
    components: list[MealComponent] | None = None


class ConfirmMealRequest(BaseModel):
    name: str = Field(..., min_length=1)
    calories: float = Field(..., ge=0.0)
    protein_g: float = Field(..., ge=0.0)
    carbs_g: float = Field(..., ge=0.0)
    fat_g: float = Field(..., ge=0.0)
    scale: float = Field(default=1.0, gt=0.0)
    source: Literal["staple", "usda", "manual"] = "usda"
    staple_id: str | None = None
    components: list[MealComponent] | None = None
    log_date: str | None = None
    notes: str | None = None


class EditLastMealRequest(BaseModel):
    log_date: str | None = None
    name: str | None = None
    calories: float | None = Field(default=None, ge=0.0)
    protein_g: float | None = Field(default=None, ge=0.0)
    carbs_g: float | None = Field(default=None, ge=0.0)
    fat_g: float | None = Field(default=None, ge=0.0)
    notes: str | None = None


class LogWeightRequest(BaseModel):
    weight_lb: float = Field(..., gt=0.0)
    note: str | None = None
    log_date: str | None = None


class UpdateActivityRequest(BaseModel):
    log_date: str | None = None
    steps: int | None = Field(default=None, ge=0)
    calories_burned: float | None = Field(default=None, ge=0.0)
    active_calories: float | None = Field(default=None, ge=0.0)
    phase: Literal["cut", "maintenance", "bulk"] | None = None
    target_calorie_delta: float | None = None
    calorie_target: float | None = Field(default=None, ge=0.0)
    activity_source: Literal["manual", "pixel_watch"] | None = None


class LogWorkoutRequest(BaseModel):
    title: str = Field(..., min_length=1)
    exercises: list[dict[str, Any]]
    location: str = "Life Time"
    duration_min: int | None = Field(default=None, ge=0)
    calories_burned: float | None = Field(default=None, ge=0.0)
    notes: str | None = None
    log_date: str | None = None


class UpdateWorkoutRequest(BaseModel):
    title: str | None = Field(default=None, min_length=1)
    exercises: list[dict[str, Any]] | None = None
    location: str | None = None
    duration_min: int | None = Field(default=None, ge=0)
    calories_burned: float | None = Field(default=None, ge=0.0)
    notes: str | None = None


class ChatImageInput(BaseModel):
    base64: str = Field(..., min_length=1)
    mime_type: str = "image/jpeg"


class ChatRequest(BaseModel):
    message: str = Field(default="")
    image_base64: str | None = None
    image_mime_type: str = "image/jpeg"
    images: list[ChatImageInput] = Field(default_factory=list)
    session_id: str | None = None
    log_date: str | None = None

    def normalized_images(self) -> list[ChatImageInput]:
        items = list(self.images)
        if self.image_base64:
            items.append(
                ChatImageInput(
                    base64=self.image_base64,
                    mime_type=self.image_mime_type,
                )
            )
        return items


class TranscribeRequest(BaseModel):
    audio_base64: str = Field(..., min_length=1)
    mime_type: str = "audio/m4a"


# --- UI Card Extraction Helpers ---


def _extract_cards_from_payload(obj: Any, found: list[dict[str, Any]]) -> None:
    """Recursively extracts unique `ui_card` dicts from ADK/MCP tool responses."""
    if isinstance(obj, dict):
        if "ui_card" in obj and isinstance(obj["ui_card"], dict):
            card = obj["ui_card"]
            fingerprint = json.dumps(card, sort_keys=True)
            if not any(json.dumps(existing, sort_keys=True) == fingerprint for existing in found):
                found.append(card)
        for val in obj.values():
            _extract_cards_from_payload(val, found)
    elif isinstance(obj, list):
        for item in obj:
            _extract_cards_from_payload(item, found)
    elif isinstance(obj, str) and '"ui_card"' in obj:
        try:
            parsed = json.loads(obj)
            _extract_cards_from_payload(parsed, found)
        except json.JSONDecodeError:
            pass


def _extract_event_reply_and_cards(event: Any) -> tuple[list[str], list[dict[str, Any]]]:
    """Extracts assistant text parts and tool `ui_card` payloads from an ADK/Agent Engine event."""
    texts: list[str] = []
    cards: list[dict[str, Any]] = []

    if isinstance(event, dict):
        content = event.get("content") or {}
        parts = content.get("parts") or []
        for part in parts:
            if not isinstance(part, dict):
                continue
            if part.get("text"):
                texts.append(str(part["text"]))
            if "function_response" in part:
                _extract_cards_from_payload(part["function_response"], cards)
            if "functionResponse" in part:
                _extract_cards_from_payload(part["functionResponse"], cards)
        return texts, cards

    content = getattr(event, "content", None)
    parts = getattr(content, "parts", None) or []
    for part in parts:
        text = getattr(part, "text", None)
        if text:
            texts.append(str(text))
        fn_resp = getattr(part, "function_response", None)
        if fn_resp is not None:
            resp_data = getattr(fn_resp, "response", None)
            _extract_cards_from_payload(resp_data, cards)
    return texts, cards


# --- FastAPI App Factory ---


def create_api_app(
    ledger: LedgerService | None = None,
    handlers: FitnessToolHandlers | None = None,
    auth_token: str | None = None,
    chat_executor: Any | None = None,
    transcribe_executor: Any | None = None,
) -> FastAPI:
    """Creates the unified FastAPI + Streamable HTTP MCP application."""
    svc = ledger or LedgerService()
    tool_handlers = handlers or FitnessToolHandlers(ledger=svc)
    mcp_server = create_mcp_server(handlers=tool_handlers)
    mcp_http_app = mcp_server.streamable_http_app(
        streamable_http_path="/",
        json_response=True,
        stateless_http=True,
        transport_security=TransportSecuritySettings(
            enable_dns_rebinding_protection=False
        ),
    )
    expected_token = config.API_AUTH_TOKEN if auth_token is None else auth_token

    # Lazily constructed local ADK runner when AGENT_ENGINE_RESOURCE_NAME is unset
    local_runner_state: dict[str, Any] = {}

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        async with mcp_server.session_manager.run():
            yield

    app = FastAPI(
        title="ct-fitness-coach API & MCP Server",
        version="0.2.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def bearer_auth_middleware(request: Request, call_next):
        if request.url.path == "/health" or request.method == "OPTIONS":
            return await call_next(request)
        if expected_token:
            auth_header = request.headers.get("authorization", "")
            if auth_header != f"Bearer {expected_token}":
                return JSONResponse(
                    status_code=401,
                    content={"detail": "Unauthorized: invalid or missing bearer token."},
                )
        return await call_next(request)

    async def _run_chat(req: ChatRequest) -> tuple[str, str, list[dict[str, Any]]]:
        if chat_executor is not None:
            return await chat_executor(req)

        # Deployed mode: proxy to Vertex AI Agent Runtime using Cloud Run's service account
        if config.AGENT_ENGINE_RESOURCE_NAME:
            import vertexai
            from vertexai import agent_engines

            vertexai.init(
                project=config.GOOGLE_CLOUD_PROJECT,
                location=config.AGENT_ENGINE_LOCATION,
            )
            remote_app = agent_engines.get(config.AGENT_ENGINE_RESOURCE_NAME)
            session_id = req.session_id
            if not session_id:
                created = await remote_app.async_create_session(user_id="chris")
                session_id = created["id"]

            staged_images = req.normalized_images()
            message_payload: Any = req.message or "Please review these meal photos."
            if staged_images:
                default_prompt = (
                    "Please estimate these meal photos for confirmation."
                    if len(staged_images) > 1
                    else "Please estimate this meal photo for confirmation."
                )
                parts_payload: list[dict[str, Any]] = [
                    {"text": req.message or default_prompt}
                ]
                for img in staged_images:
                    parts_payload.append(
                        {
                            "inline_data": {
                                "mime_type": img.mime_type,
                                "data": img.base64,
                            }
                        }
                    )
                message_payload = {"role": "user", "parts": parts_payload}

            reply_chunks: list[str] = []
            cards: list[dict[str, Any]] = []
            async for event in remote_app.async_stream_query(
                user_id="chris",
                session_id=session_id,
                message=message_payload,
            ):
                texts, ev_cards = _extract_event_reply_and_cards(event)
                reply_chunks.extend(texts)
                cards.extend(ev_cards)

            reply_text = "\n".join(reply_chunks).strip()
            if not reply_text:
                if cards:
                    reply_text = "Updated — see card below."
                else:
                    logging.getLogger(__name__).warning(
                        "Agent Runtime returned empty reply and zero cards for session %s",
                        session_id,
                    )
                    reply_text = (
                        "Coach didn't return a response (possible runtime or MCP tool connection issue). "
                        "Nothing was logged — please try again."
                    )
            return session_id, reply_text, cards

        # Local single-process dev mode: run ADK Agent in-process with direct handlers
        from google.adk.runners import Runner
        from google.adk.sessions import InMemorySessionService
        from google.genai import types
        from fitness_coach.agent import create_coach_agent

        if "runner" not in local_runner_state:
            session_service = InMemorySessionService()
            local_agent = create_coach_agent(tools=tool_handlers.as_adk_tools())
            local_runner_state["session_service"] = session_service
            local_runner_state["runner"] = Runner(
                agent=local_agent,
                app_name="ct_fitness_coach",
                session_service=session_service,
            )

        session_service = local_runner_state["session_service"]
        runner = local_runner_state["runner"]
        session_id = req.session_id
        if session_id:
            existing = await session_service.get_session(
                app_name="ct_fitness_coach", user_id="chris", session_id=session_id
            )
            if existing is None:
                session_id = None
        if not session_id:
            created = await session_service.create_session(
                app_name="ct_fitness_coach", user_id="chris"
            )
            session_id = created.id

        parts: list[types.Part] = []
        if req.message:
            parts.append(types.Part.from_text(text=req.message))
        for img in req.normalized_images():
            parts.append(
                types.Part.from_bytes(
                    data=base64.b64decode(img.base64),
                    mime_type=img.mime_type,
                )
            )
        if not parts:
            parts.append(types.Part.from_text(text="Give me today's macro summary."))

        content = types.Content(role="user", parts=parts)
        reply_chunks = []
        cards = []
        async for event in runner.run_async(
            user_id="chris",
            session_id=session_id,
            new_message=content,
        ):
            texts, ev_cards = _extract_event_reply_and_cards(event)
            if event.is_final_response() and texts:
                reply_chunks = texts
            cards.extend(ev_cards)

        return session_id, "\n".join(reply_chunks).strip() or "Done.", cards

    # --- Health ---

    @app.get("/health")
    def health() -> dict[str, Any]:
        return {
            "status": "ok",
            "model": config.ACTIVE_AGENT_MODEL,
            "agent_runtime_connected": bool(config.AGENT_ENGINE_RESOURCE_NAME),
        }

    # --- Deterministic Mobile REST Endpoints (Layer 1) ---

    @app.get("/api/today")
    def get_today(
        date: str | None = Query(default=None),
        seed_staples: bool = Query(default=True),
    ) -> dict[str, Any]:
        log, summary = svc.get_daily_summary(log_date=date)
        staples = svc.list_staples(seed_if_empty=seed_staples)
        return {
            "log": log.model_dump(),
            "summary": summary.model_dump(),
            "staples": [s.model_dump() for s in staples],
        }

    @app.get("/api/staples")
    def list_staples(seed_if_empty: bool = Query(default=True)) -> dict[str, Any]:
        staples = svc.list_staples(seed_if_empty=seed_if_empty)
        return {"staples": [s.model_dump() for s in staples]}

    @app.post("/api/staples")
    def upsert_staple(staple: StapleItem) -> dict[str, Any]:
        saved = svc.save_staple(staple)
        return {"staple": saved.model_dump()}

    @app.delete("/api/staples/{staple_id}")
    def delete_staple_endpoint(staple_id: str) -> dict[str, Any]:
        removed = svc.delete_staple(staple_id)
        if removed is None:
            raise HTTPException(
                status_code=404, detail=f"Staple '{staple_id}' not found."
            )
        staples = svc.list_staples(seed_if_empty=False)
        return {
            "removed": removed.model_dump(),
            "staples": [s.model_dump() for s in staples],
        }

    @app.post("/api/staples/{staple_id}/log")
    def log_staple_endpoint(staple_id: str, body: StapleLogRequest) -> dict[str, Any]:
        try:
            log, meal, summary = svc.log_staple(
                staple_id=staple_id,
                multiplier=body.multiplier,
                log_date=body.log_date,
                notes=body.notes,
                components=body.components,
            )
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        return {
            "meal": meal.model_dump(),
            "log": log.model_dump(),
            "summary": summary.model_dump(),
        }

    @app.post("/api/meals/confirm")
    def confirm_meal_endpoint(body: ConfirmMealRequest) -> dict[str, Any]:
        label = body.name if body.scale == 1.0 else f"{body.name} ({body.scale:g}x)"
        scaled_components: list[MealComponent] = []
        if body.components:
            for comp in body.components:
                scaled_components.append(
                    comp.model_copy(
                        update={
                            "quantity": round(comp.quantity * body.scale, 2),
                            "calories": round(comp.calories * body.scale, 1),
                            "protein_g": round(comp.protein_g * body.scale, 1),
                            "carbs_g": round(comp.carbs_g * body.scale, 1),
                            "fat_g": round(comp.fat_g * body.scale, 1),
                        }
                    )
                )
        log, meal, summary = svc.log_meal_entry(
            name=label,
            calories=round(body.calories * body.scale, 1),
            protein_g=round(body.protein_g * body.scale, 1),
            carbs_g=round(body.carbs_g * body.scale, 1),
            fat_g=round(body.fat_g * body.scale, 1),
            source=body.source,
            staple_id=body.staple_id,
            components=scaled_components,
            notes=body.notes,
            log_date=body.log_date,
        )
        return {
            "meal": meal.model_dump(),
            "log": log.model_dump(),
            "summary": summary.model_dump(),
        }

    @app.patch("/api/meals/last")
    def edit_last_meal_endpoint(body: EditLastMealRequest) -> dict[str, Any]:
        try:
            log, meal, summary = svc.edit_last_meal(
                log_date=body.log_date,
                name=body.name,
                calories=body.calories,
                protein_g=body.protein_g,
                carbs_g=body.carbs_g,
                fat_g=body.fat_g,
                notes=body.notes,
            )
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        return {
            "meal": meal.model_dump(),
            "log": log.model_dump(),
            "summary": summary.model_dump(),
        }

    @app.post("/api/meals/undo-last")
    def undo_last_meal_endpoint(date: str | None = Query(default=None)) -> dict[str, Any]:
        log, removed, summary = svc.undo_last_meal(log_date=date)
        if removed is None:
            raise HTTPException(status_code=404, detail="No meals logged to undo.")
        return {
            "removed": removed.model_dump(),
            "log": log.model_dump(),
            "summary": summary.model_dump(),
        }

    @app.delete("/api/meals/{meal_id}")
    def delete_meal_endpoint(
        meal_id: str, date: str | None = Query(default=None)
    ) -> dict[str, Any]:
        log, removed, summary = svc.delete_meal_by_id(meal_id=meal_id, log_date=date)
        if removed is None:
            raise HTTPException(status_code=404, detail=f"Meal '{meal_id}' not found.")
        return {
            "removed": removed.model_dump(),
            "log": log.model_dump(),
            "summary": summary.model_dump(),
        }

    @app.post("/api/weight")
    def log_weight_endpoint(body: LogWeightRequest) -> dict[str, Any]:
        log, summary = svc.log_weight(
            weight_lb=body.weight_lb, note=body.note, log_date=body.log_date
        )
        return {"log": log.model_dump(), "summary": summary.model_dump()}

    @app.post("/api/activity")
    def update_activity_endpoint(body: UpdateActivityRequest) -> dict[str, Any]:
        log, summary = svc.update_activity(
            log_date=body.log_date,
            steps=body.steps,
            calories_burned=body.calories_burned,
            active_calories=body.active_calories,
            phase=body.phase,
            target_calorie_delta=body.target_calorie_delta,
            calorie_target=body.calorie_target,
            activity_source=body.activity_source,
        )
        return {"log": log.model_dump(), "summary": summary.model_dump()}

    @app.get("/api/workouts")
    def list_workouts_endpoint(limit: int = Query(default=20, ge=1, le=100)) -> dict[str, Any]:
        workouts = svc.list_workouts(limit=limit)
        return {"workouts": [w.model_dump() for w in workouts]}

    @app.post("/api/workouts")
    def log_workout_endpoint(body: LogWorkoutRequest) -> dict[str, Any]:
        workout = svc.log_workout(
            title=body.title,
            exercises=body.exercises,
            location=body.location,
            duration_min=body.duration_min,
            calories_burned=body.calories_burned,
            notes=body.notes,
            log_date=body.log_date,
        )
        return {"workout": workout.model_dump()}

    @app.post("/api/workouts/undo-last")
    def undo_last_workout_endpoint() -> dict[str, Any]:
        removed = svc.undo_last_workout()
        if removed is None:
            raise HTTPException(status_code=404, detail="No workouts logged to undo.")
        return {"removed": removed.model_dump()}

    @app.patch("/api/workouts/{workout_id}")
    def update_workout_endpoint(
        workout_id: str, body: UpdateWorkoutRequest
    ) -> dict[str, Any]:
        updated = svc.update_workout(
            workout_id=workout_id,
            title=body.title,
            exercises=body.exercises,
            location=body.location,
            duration_min=body.duration_min,
            calories_burned=body.calories_burned,
            notes=body.notes,
        )
        if updated is None:
            raise HTTPException(
                status_code=404, detail=f"Workout '{workout_id}' not found."
            )
        workouts = svc.list_workouts(limit=20)
        return {
            "workout": updated.model_dump(),
            "workouts": [w.model_dump() for w in workouts],
        }

    @app.delete("/api/workouts/{workout_id}")
    def delete_workout_endpoint(workout_id: str) -> dict[str, Any]:
        removed = svc.delete_workout(workout_id)
        if removed is None:
            raise HTTPException(
                status_code=404, detail=f"Workout '{workout_id}' not found."
            )
        workouts = svc.list_workouts(limit=20)
        return {
            "removed": removed.model_dump(),
            "workouts": [w.model_dump() for w in workouts],
        }

    @app.post("/api/transcribe")
    async def transcribe_endpoint(body: TranscribeRequest) -> dict[str, Any]:
        """Transcribes short voice clips via Gemini Helium native audio understanding."""
        try:
            if transcribe_executor is not None:
                text = await transcribe_executor(body)
            else:
                from google import genai
                from google.genai import types

                client = genai.Client(
                    vertexai=True,
                    project=config.GOOGLE_CLOUD_PROJECT,
                    location=config.GOOGLE_CLOUD_LOCATION,
                )
                audio_bytes = base64.b64decode(body.audio_base64)
                response = client.models.generate_content(
                    model=config.FAST_AGENT_MODEL,
                    contents=[
                        types.Part.from_bytes(
                            data=audio_bytes,
                            mime_type=body.mime_type,
                        ),
                        (
                            "Transcribe this short voice note accurately, preserving "
                            "food names, portions, macros, and gym/lifting terminology "
                            "(e.g. sets, reps, weights). Return ONLY the plain transcript "
                            "text with no preamble, quotes, or commentary."
                        ),
                    ],
                )
                text = (response.text or "").strip()
        except Exception as exc:
            raise HTTPException(
                status_code=500, detail=f"Transcription failed: {exc}"
            ) from exc
        return {"text": text, "model": config.FAST_AGENT_MODEL}

    # --- Chat Proxy (Agent Runtime in Cloud / Local ADK Runner in Dev) ---

    @app.post("/api/chat")
    async def chat_endpoint(body: ChatRequest) -> dict[str, Any]:
        try:
            session_id, reply, cards = await _run_chat(body)
        except Exception as exc:
            raise HTTPException(status_code=500, detail=f"Chat failed: {exc}") from exc
        log, summary = svc.get_daily_summary(log_date=body.log_date)
        staples = svc.list_staples(seed_if_empty=False)
        return {
            "session_id": session_id or str(uuid.uuid4()),
            "reply": reply,
            "cards": cards,
            "log": log.model_dump(),
            "summary": summary.model_dump(),
            "staples": [s.model_dump() for s in staples],
        }

    # Mount the Streamable HTTP MCP server at /mcp
    app.mount("/mcp", mcp_http_app)
    return app


app = create_api_app()
