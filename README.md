# ct-fitness-coach

A personal AI fitness coach, macro tracker, and lightweight **software factory** experiment built with **Google's Agent Development Kit (ADK)**, **Streamable HTTP MCP 2.x on Cloud Run**, **Vertex AI Agent Runtime (`gemini-4-neon`)**, **Cloud Firestore**, and an **Expo React Native** mobile app with native **Generative UI** cards.

---

## Why This Exists

Logging food in MyFitnessPal while separately snapping meal photos and strategizing in Gemini creates constant context switching—and most personal apps die on Day 30 because tweaking them takes too much effort. This repo combines both into one personal system built around two core ideas:

1. **A 3-Layer Agentic Stack (Zero LLM Arithmetic):**
   - **Layer 1 — Deterministic Python (`fitness_coach/services/`):** All macro scaling, multi-item summation, phase-based calorie budgets (`calories_burned + phase_delta`), and atomic Firestore CRUD (`daily_logs`, `workouts`, `staples`).
   - **Layer 2 — Verified Data (`nutrition_lookup.py`, `usda_fdc.py`):** Strict precedence—verified recurring Firestore `staples` first, falling back to USDA FoodData Central (`SR Legacy`), never silent guesses.
   - **Layer 3 — Reasoning & Vision (`agent.py` on `gemini-4-neon`):** Natural-language parsing, native multimodal meal-photo vision, and coaching grounded in a single human-owned domain constitution ([coach_guide.md](coach_guide.md)).
2. **A Lightweight Personal Software Factory:**
   - Monorepo (`fitness_coach/` + `mobile/` + `docs/`) with strict `AGENTS.md` / `CLAUDE.md` guardrails, Architecture Decision Records ([docs/DECISIONS.md](docs/DECISIONS.md)), and a `<2s` offline test suite so new capabilities ship cleanly via plain-English plans and atomic PRs.

---

## System Architecture

```mermaid
flowchart TB
    Mobile["Expo React Native App (mobile/) — Today · Workouts · Coach · Trends"]
    Playground["Vertex AI Agent Runtime Playground & Local adk web"]

    subgraph CloudRun["Cloud Run: ct-fitness-coach-api (Layers 1 & 2)"]
        REST["/api/* — Deterministic REST (1-tap staples, meals, workouts)"]
        MCP["/mcp/ — Streamable HTTP MCP 2.x Server (8 tools)"]
        Proxy["/api/chat — Thin Proxy to Agent Runtime"]
    end

    subgraph AgentRuntime["Vertex AI Agent Runtime (Layer 3)"]
        Agent["ADK root_agent (gemini-4-neon) + coach_guide.md + Multimodal Vision"]
    end

    Firestore[("Cloud Firestore")]
    USDA["USDA FoodData Central (SR Legacy)"]

    Mobile -->|"HTTPS + Bearer Token"| REST
    Mobile -->|"HTTPS + Bearer Token"| Proxy
    Playground -->|"Direct UI"| Agent
    Proxy -->|"IAM Service Account"| Agent
    Agent -->|"McpToolset (Streamable HTTP + Bearer)"| MCP
    REST --> Firestore
    MCP --> Firestore
    MCP --> USDA
```

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for the full system map, invariants, and deploy commands, [docs/DECISIONS.md](docs/DECISIONS.md) for Architecture Decision Records, and [docs/STATUS.md](docs/STATUS.md) for current epic status and operational gotchas.

---

## Quick Start (Local Development)

### Prerequisites
- Python 3.12+ with [`uv`](https://docs.astral.sh/uv/)
- Node.js 22+ & Expo Go (for `mobile/`)
- A GCP project with Cloud Firestore + Vertex AI enabled and local ADC (`gcloud auth application-default login`)
- A free [USDA FoodData Central API key](https://fdc.nal.usda.gov/api-key-signup)

### 1. Backend & MCP Server

```bash
cp fitness_coach/.env.example fitness_coach/.env
# Fill in GOOGLE_CLOUD_PROJECT, FIRESTORE_PROJECT_ID, USDA_API_KEY, and API_AUTH_TOKEN

uv sync
uv run pytest tests/unit -v
uv run uvicorn fitness_coach.api:app --host 0.0.0.0 --port 8000 --reload
```

### 2. Local ADK Web UI (Optional)

```bash
uv run adk web --port 8001
```

### 3. Mobile App (`mobile/`)

```bash
cp mobile/.env.example mobile/.env
# Point EXPO_PUBLIC_API_URL to your local Mac LAN IP or deployed Cloud Run URL

cd mobile
npm install
npm run typecheck
npx expo start
```

---

## Project Documentation

- [coach_guide.md](coach_guide.md) — Human-owned domain constitution (targets, dietary exclusions, staples, coaching style)
- [AGENTS.md](AGENTS.md) / [CLAUDE.md](CLAUDE.md) — Agent operating rules, model tiering, and Docs-as-Code Gate
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — Living current-state architecture & commands
- [docs/REQUIREMENTS.md](docs/REQUIREMENTS.md) — Living Requirements Ledger (`REQ-xxx`) feeding automated tests & Epic 5 Runtime Evals
- [docs/DECISIONS.md](docs/DECISIONS.md) — Architecture Decision Records (ADRs)
- [docs/STATUS.md](docs/STATUS.md) — Epic tracker, backlog, and operational gotchas
