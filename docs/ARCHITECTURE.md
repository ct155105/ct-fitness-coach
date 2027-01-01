# System Architecture (`ct-fitness-coach`)

> **Living Document:** Always rewrite this file to reflect **current truth**—never append historical changelogs here. Architectural rationale lives in `docs/DECISIONS.md`; epic progress & gotchas live in `docs/STATUS.md`; personal live cloud URLs/IDs live in gitignored `docs/LOCAL_ENV.md`.

## 1. High-Level Topology

```mermaid
flowchart TB
    Mobile["Expo React Native App (mobile/) — Today · Workouts · Coach · Trends"]
    Playground["Vertex AI Agent Runtime Playground & Local adk web"]

    subgraph CloudRun["Cloud Run: ct-fitness-coach-api (1Gi · Layers 1 & 2)"]
        REST["/api/* — Deterministic REST (1-tap staples, meals, workouts)"]
        MCP["/mcp/ — Streamable HTTP MCP 2.x Server (12 tools)"]
        Proxy["/api/chat — Thin Proxy to Agent Runtime"]
    end

    subgraph AgentRuntime["Vertex AI Agent Runtime (us-central1 · Layer 3)"]
        Agent["ADK root_agent (gemini-4-neon) + coach_guide.md + Multimodal Vision"]
    end

    Firestore[("Cloud Firestore: (default) Native")]
    USDA["USDA FoodData Central (SR Legacy + Branded)"]

    Mobile -->|"HTTPS + Bearer Token"| REST
    Mobile -->|"HTTPS + Bearer Token"| Proxy
    Playground -->|"Direct UI"| Agent
    Proxy -->|"IAM Service Account"| Agent
    Agent -->|"McpToolset (Streamable HTTP + Bearer)"| MCP
    REST --> Firestore
    MCP --> Firestore
    MCP --> USDA
```

## 2. Cloud Infrastructure Shape

*(Actual project numbers, service URLs, and Agent Engine IDs are kept in gitignored `docs/LOCAL_ENV.md` and `.env`.)*

| Resource | Configuration |
|---|---|
| **GCP Project** | Dedicated single-app project (`<GCP_PROJECT_ID>`) |
| **Cloud Firestore** | Database `(default)` in `nam5` (`FIRESTORE_NATIVE`, `STANDARD`, free tier) |
| **Firestore Collections** | `daily_logs/{YYYY-MM-DD}`, `workouts/{YYYY-MM-DD}_{short_id}`, `staples/{slug}` |
| **Cloud Run API + MCP** | `ct-fitness-coach-api` (`us-central1`, `1Gi` RAM, Bearer-protected `/api/*` & `/mcp/`) |
| **Vertex AI Agent Runtime** | `projects/<PROJECT_NUMBER>/locations/us-central1/reasoningEngines/<AGENT_ENGINE_ID>` (`--otel_to_cloud`) |

## 3. Repository Layout

- `coach_guide.md` — **Human-owned domain constitution** (targets, cut/maint/bulk rule, dietary exclusions, staples, tone). Never edit silently.
- `fitness_coach/` — Python 3.12 (`uv`) backend & ADK agent:
  - `config.py` — Centralized `.env` config (`FIRESTORE_PROJECT_ID` intentionally separate from `GOOGLE_CLOUD_PROJECT`).
  - `models.py` — Pydantic v2 schemas (`DailyLog`, `MealEntry`, `MealComponent`, `MacroTotals`, `WorkoutSession`, `StapleItem`) with deterministic `effective_calorie_target()` and composite ingredient rollup.
  - `services/` — **Layers 1 & 2 (zero ADK imports)**: `firestore_client.py`, `nutrition_math.py`, `ledger.py`, `usda_fdc.py`, `nutrition_lookup.py`.
  - `ui_cards.py` — Typed Pydantic v2 **Structured Generative UI** card union (`meal_logged`, `meal_options`, `photo_confirm`, `workout_logged`, `macro_snapshot`).
  - `mcp_server.py` — Stateless Streamable HTTP **MCP 2.x (`MCPServer`)** exposing 12 deterministic tools (including `list_staples`, `save_staple`, `delete_staple`, `delete_workout`, and composite `component_overrides`).
  - `api.py` — Unified FastAPI app mounting `/mcp`, `/api/*`, `/api/transcribe` (push-to-talk audio transcription via `gemini-helium`), and `/api/chat` (bearer-token protected; `/health` public).
  - `agent.py` — ADK `root_agent` on `gemini-4-neon`, wired to `/mcp/` via `McpToolset(StreamableHTTPConnectionParams(...))`.
  - `requirements.txt` & `.ae_ignore` — Packaging manifest for `adk deploy agent_engine`.
- `mobile/` — Expo SDK 58 + TypeScript + Expo Router 4-tab React Native app (`app/(tabs)/`, `src/api.ts`, `src/context/LedgerContext.tsx`, `src/components/cards/GenUICardRenderer.tsx`).
- `tests/` — Fast offline `tests/unit/` (<2s) + live `tests/integration/` (Firestore, USDA, Streamable HTTP MCP).
- `docs/` — Living architecture (`ARCHITECTURE.md`), ADRs (`DECISIONS.md`), and handoff status (`STATUS.md`).

## 4. Non-Negotiable Architectural Invariants

1. **Zero LLM Arithmetic:** All macro scaling, multi-item summation, and remaining-budget calculations run in Layer 1 Python (`nutrition_math.py` / `models.py`).
2. **Strict Layer 2 Precedence:** Verified Firestore `staples` ALWAYS take precedence over USDA FoodData Central, which takes precedence over manual estimates.
3. **Single Data/Secret Boundary:** Only Cloud Run holds Firestore IAM and `USDA_API_KEY`. Agent Runtime calls Cloud Run via `/mcp/`, and `mobile/` only talks to Cloud Run via HTTPS + Bearer token (never raw GCP IAM).
4. **Hybrid Confirmation:** 1-tap staples and explicit text/voice logs commit immediately with 5-second Undo/Edit; meal photos emit `photo_confirm` cards (`propose_photo_meal`) without writing to Firestore until confirmed.
5. **Structured Generative UI:** Tools emit validated `ui_card` dicts extracted deterministically (and deduplicated across MCP 2.x `content`/`structuredContent`); `mobile/` renders native React Native cards—never raw LLM HTML.

## 5. Standard Commands

```bash
# Fast offline unit tests (< 2s)
uv run pytest tests/unit -v

# Live integration tests (Firestore ADC + USDA FDC + Streamable HTTP MCP)
uv run pytest tests/integration -v

# Mobile strict TypeScript check
npm --prefix mobile run typecheck

# Local dev: FastAPI + MCP (:8000), optional ADK Web (:8001), Expo Go
uv run uvicorn fitness_coach.api:app --host 0.0.0.0 --port 8000 --reload
uv run adk web --port 8001
cd mobile && npx expo start

# Deploy Cloud Run (preserves existing env vars)
gcloud run deploy ct-fitness-coach-api --project=<GCP_PROJECT_ID> --region=us-central1 --source=. --allow-unauthenticated --memory=1Gi --quiet

# Deploy / update Vertex AI Agent Runtime (sync coach_guide.md bundle first!)
cp coach_guide.md fitness_coach/_coach_guide_bundle.md
uv run adk deploy agent_engine --project=<GCP_PROJECT_ID> --region=us-central1 --agent_engine_id=<AGENT_ENGINE_ID> --display_name="CT Fitness Coach" --otel_to_cloud fitness_coach
rm -f fitness_coach/_coach_guide_bundle.md
```
