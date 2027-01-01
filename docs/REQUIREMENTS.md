# Requirements Ledger (`docs/REQUIREMENTS.md`)

> **Living Specification & Eval Source of Truth:** Every functional, UX, and safety requirement gets a stable `REQ-ID`, acceptance criteria, and a mapped automated test or Epic 5 Runtime Eval case. Update this file in the same commit/PR whenever requirements are added or changed (per `AGENTS.md`'s Docs-as-Code Gate).

---

## Core Domain & 3-Layer Accuracy

| ID | Requirement | Status | Acceptance Criteria | Verification / Future Eval Target |
|---|---|---|---|---|
| **REQ-001** | **Human-owned domain constitution (`coach_guide.md`)** | Implemented | Agent dynamically loads `coach_guide.md` at runtime; coding agents never edit it silently without explicit owner approval. | `tests/unit/test_agent_boot.py` + `AGENTS.md` rule |
| **REQ-002** | **Zero LLM macro arithmetic (Layer 1 Python)** | Implemented | All gram scaling, multi-item summation, and remaining calorie/protein budgets are computed deterministically in Python (`nutrition_math.py` / `models.py`). | `tests/unit/test_nutrition_math.py` + Eval: agent always calls `log_meal`/`propose_photo_meal` with item breakdowns |
| **REQ-003** | **Strict Layer 2 lookup precedence (Staples → USDA → Manual)** | Implemented | Known recurring staples (`staples` collection) always resolve with exact fixed macros before calling USDA FoodData Central (`SR Legacy`) or falling back to manual estimation. | `tests/unit/test_nutrition_lookup.py` + Eval trajectory: `lookup_food` hits staple with zero USDA call |
| **REQ-004** | **Phase-based dynamic calorie target** | Implemented | Daily calorie target computes `calories_burned + target_calorie_delta` (`Cut = -500`, `Maintenance = 0`, `Bulk = +250`), falling back to `2,600 kcal` baseline when burn is unset. | `tests/unit/test_models.py` + `tests/unit/test_nutrition_math.py` |
| **REQ-005** | **Strict dietary exclusions (zero beef / zero pork)** | Implemented | Agent never recommends beef or pork in meal ideas, swaps, or examples. | `tests/unit/test_agent_boot.py` + **Epic 5 Eval safety rubric (0% beef/pork violation rate)** |
| **REQ-006** | **Early-protein anchor tracking (40–50g before noon)** | Implemented | Daily summary tracks morning protein consumed before noon local time (`America/New_York`) and flags `early_anchor_hit >= 40g`. | `tests/unit/test_nutrition_math.py` + **Epic 5 weekly coaching eval** |

---

## Logging, Corrections & Mobile UX

| ID | Requirement | Status | Acceptance Criteria | Verification / Future Eval Target |
|---|---|---|---|---|
| **REQ-007** | **Fast 5-second Edit & Undo without orphans** | Implemented | `edit_last_entry` and `undo_last_entry` cleanly update/remove the latest meal or workout in Firestore and recalculate daily totals deterministically. | `tests/unit/test_ledger_and_mcp.py`, `tests/integration/test_firestore_smoke.py` + Eval trajectory |
| **REQ-008** | **Hybrid Confirmation for meal photos** | Implemented | Explicit text/voice log commands write immediately with Undo; meal photos invoke `propose_photo_meal` (rendering a `photo_confirm` card with `0.75x/1x/1.25x` scale + `Log Meal` / `Just Strategize`) without writing to Firestore until confirmed. | `tests/unit/test_ledger_and_mcp.py` + **Epic 5 multimodal eval: photo turn must call `propose_photo_meal`, never `log_meal`** |
| **REQ-009** | **Multi-photo staging queue with optional voice/text context** | Implemented | User can attach one or more photos (Camera or Library, resized to `1024px` JPEG) into a staging tray above the Coach composer, optionally dictate or type context (e.g., restaurant name, skipped dressing), and send all photos together in one turn—and see all sent photos inline in the chat bubble. | `tests/unit/test_api.py` (multi-image payload) + Mobile QA + **Epic 5 multi-photo eval** |
| **REQ-010** | **Push-to-talk speech-to-text into editable input box** | Implemented | Tapping 🎙 records audio and tapping ⏹ transcribes via `gemini-helium` (`/api/transcribe`), dropping text into the composer input box for glance/edit rather than auto-sending. | `tests/unit/test_api.py` (`/api/transcribe`) + Mobile QA |
| **REQ-011** | **Immediate cross-tab workout visibility with full set details** | Implemented | Workouts logged via Coach chat immediately sync to `Today` and top of `Workouts` (with pull-to-refresh), displaying title, location, exercises, and every set's weight (`lb`) × reps. | Mobile QA + `LedgerContext` sync |
| **REQ-012** | **Structured native Generative UI cards (deduplicated)** | Implemented | MCP tool responses emit typed `ui_card` payloads rendered as native React Native components (`meal_logged`, `meal_options`, `photo_confirm`, `workout_logged`, `macro_snapshot`), deduplicated across MCP 2.x `content`/`structuredContent`. | `tests/unit/test_api.py` + Mobile QA |
| **REQ-019** | **Native Markdown rendering in Coach chat bubbles** | Implemented | Coach replies render headings (`#`/`##`/`###`), `**bold**`, `*italic*`, bullet/numbered lists, and `` `inline code` `` cleanly in both Light and Dark themes without showing raw Markdown syntax. | Mobile QA (`MarkdownText.tsx`) |
| **REQ-020** | **Branded packaged food lookup & conversational `save_staple`** | Implemented | USDA `SR Legacy` uses `requireAllWords=true` so whole foods match accurately while branded CPG queries cleanly fall back to USDA `Branded`; `save_staple` MCP tool lets Chris permanently save branded products (e.g., Optimum Nutrition Whey) or recipes as verified Firestore staples. | `tests/unit/test_ledger_and_mcp.py`, `tests/integration/test_mcp_and_usda.py` + Eval trajectory |
| **REQ-021** | **Single-shot multi-item meal logging without nagging** | Implemented | When Chris explicitly describes a multi-item meal or shake in text/voice, Coach looks up components and logs the full meal in one `log_meal` call rather than asking to log ingredients individually. | **Epic 5 Eval trajectory:** multi-item text log emits single `log_meal` call |
| **REQ-022** | **Staples visibility, management & deletion (UI + Coach)** | Implemented | Chris can view all saved staples (macros, verified flag, ingredients) and delete dummy/obsolete entries both in the mobile `Today` → **Manage** modal (`DELETE /api/staples/{id}`) and via Coach (`list_staples`, `delete_staple`), without deleted starter staples resurrecting. | `tests/unit/test_ledger_and_mcp.py`, `tests/unit/test_api.py` + Mobile QA |
| **REQ-023** | **Composite meals & staples (parent rollup + customizable ingredients)** | Implemented | Both `StapleItem` and `MealEntry` support optional `components[]` rolled up deterministically in Layer 1 Python. Multi-item meals stay scannable on `Today` with an expandable `▾ N ingredients` breakdown, and composite staples can be customized per-ingredient both in voice/chat (`component_overrides`, e.g., *"1 scoop whey, half banana"*) and via mobile ingredient steppers. | `tests/unit/test_ledger_and_mcp.py`, `tests/unit/test_api.py` + **Epic 5 Eval:** composite shake override emits exact rolled-up macros |
| **REQ-024** | **Workout Delete, Edit & Repeat with compact set summary** | Implemented | Workouts stay compact (`Exercise: 35 lb × 8, 35 lb × 8, 35 lb × 6`) while supporting 1-tap Delete (`DELETE /api/workouts/{id}` + `delete_workout` MCP), Edit (`PATCH /api/workouts/{id}`), Repeat (clone previous session weights/reps), and a clean non-dummy New Session builder. | `tests/unit/test_ledger_and_mcp.py`, `tests/unit/test_api.py` + Mobile QA |

---

## Coaching, Integrations & Platform Roadmap

| ID | Requirement | Status | Acceptance Criteria | Verification / Future Eval Target |
|---|---|---|---|---|
| **REQ-013** | **Restaurant / online menu nutrition lookup** | Planned (Epic 3 / Factory) | When Chris names a restaurant alongside a meal photo or text (e.g., *"Northstar Cafe grilled salmon bowl"*), agent can search online menu/nutrition info to ground macro estimates before proposing a confirmation card. | **Epic 5 Eval:** restaurant prompt invokes web/menu lookup tool + respects no beef/pork |
| **REQ-014** | **Midday course-correction & 7-day weekly synthesis** | Planned (Epic 3) | Pulls exact remaining budgets and 7-day Firestore aggregates (`daily_logs` + `workouts`) to surface 1–2 concrete actionable observations and realistic meal plans. | **Epic 3 unit tests + Epic 5 coaching quality rubric** |
| **REQ-015** | **Life Time workout progression prefill** | Planned (Epic 3) | Before/during a Life Time session, surfaces last session's weights, reps, and notes per movement for effortless progressive overload. | **Epic 3 unit tests + Mobile QA** |
| **REQ-016** | **Pixel Watch activity & burn sync (Android Health Connect)** | Backlog | Native Expo Health Connect integration syncs `steps`, `calories_burned`, `active_calories`, and workout duration/HR into `DailyLog` / `WorkoutSession` (schema fields already present). | Integration test + Mobile QA |
| **REQ-017** | **Home grocery inventory-aware meal suggestions** | Backlog | Lightweight pantry/fridge inventory store grounds Coach recommendations exclusively in ingredients currently in the house. | **Epic 4 Factory PR + Epic 5 Eval** |
| **REQ-018** | **Full Agent Runtime observability & automated runtime evals** | In Progress (Obs) / Planned (Epic 5) | OpenTelemetry traces (`google-adk[otel-gcp]`, `--otel_to_cloud`, IAM roles `cloudtrace.agent` / `logging.logWriter` / `monitoring.metricWriter`) populate Cloud Console Traces; Epic 5 grades trajectories automatically against `REQ-*` cases. | Cloud Console Traces check + **Epic 5 CI eval suite** |
