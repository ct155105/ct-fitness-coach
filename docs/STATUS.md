# Project Status & Handoff (`docs/STATUS.md`)

> Quick-start context for any human or coding agent picking up `ct-fitness-coach`. (Live personal cloud URLs/IDs are stored in gitignored `docs/LOCAL_ENV.md`.)

## Epic Tracker

| Epic | Status | Notes |
|---|---|---|
| **Epic 1: Foundation, Domain Rules & Data Model** | **Done** (Owner Signed Off) | `coach_guide.md`, Pydantic models, dedicated GCP project & Firestore `(default)`. |
| **Epic 2: Frictionless Logging, MCP + Agent Runtime & Mobile v0.1** | **Built & Deployed — Awaiting Owner QC** | All Agent QC gates green (30 unit tests, 4 live integration tests, 0 mobile TS errors, live Cloud Run + Agent Runtime + 12 MCP tools + composite meals/staples + workout Delete/Edit/Repeat verified). |
| **Epic 3: Daily Coaching & Weekly Pattern Synthesis** | **Not Started** | Midday course-correction, Life Time lift progression prefill, 7-day synthesis & `Trends` charts. |
| **Epic 4: Lightweight Software Factory** | **Not Started** | Plain-English PRD → PR evolution loop, `<10s` regression safety net, Day-30 evolution test. |
| **Epic 5: Observability & Runtime Evals** | **Not Started** | Full Cloud Trace / Agent Platform observability + automated runtime trajectory evals (`adk eval` / Gen AI Evaluation Service) gating Software Factory PRs. |

## Open Owner QC Checklist (Epic 2)

- [ ] Test `root_agent` in Vertex AI Agent Runtime Playground (URL in local `docs/LOCAL_ENV.md`) and confirm live MCP tool calls hit Cloud Run and update Firestore.
- [ ] Run `cd mobile && npx expo start` and open in Expo Go on Pixel (`mobile/.env` pointed at Cloud Run).
- [ ] Confirm exact macro values for starter staples (`homemade_mocha_latte`, `whey_protein_shake`) and flip `verified: true`.
- [ ] Log 3 real days of meals + at least 1 Life Time lifting session; spot-check totals within ~5% of MyFitnessPal.
- [ ] Mark Epic 2 Done and complete the Epic 2 Court Reporter sign-off interview in local `blog/blognotes.md`.

## Active Backlog (Post-Epic 2 / Epic 4 Software Factory Candidates)

- **Pixel Watch Activity Sync:** Native Android Health Connect integration in Expo (`steps`, `calories_burned`, `active_calories`, workout duration/HR). Schema fields are already live on `DailyLog` and `WorkoutSession`.
- **Grocery Inventory Awareness:** Pantry/fridge inventory store so Epic 3 meal recommendations only suggest meals using ingredients currently in the house.
- **Auth Upgrade:** Swap personal `API_AUTH_TOKEN` bearer auth on Cloud Run to Firebase Auth / Google Sign-In allowlisting the owner account.
- **Cost Optimization (Optional):** Route simple logging to `gemini-helium` if needed once daily usage metrics exist.

## Hard-Won Operational Gotchas (Do Not Re-Learn These!)

1. **Cloud Run Memory (`1Gi` minimum):** Importing `vertexai` inside `/api/chat` OOM-kills Cloud Run's default `512Mi` container with a silent HTTP `503`. Always deploy Cloud Run with `--memory=1Gi`.
2. **MCP SDK 2.x (`mcp>=2.4`):** `FastMCP` was renamed to `MCPServer` (`from mcp.server.mcpserver import MCPServer`). Also set `TransportSecuritySettings(enable_dns_rebinding_protection=False)` on Cloud Run so `*.run.app` Host headers aren't rejected with HTTP `421`.
3. **MCP 2.x Dual Payload Deduplication:** MCP tool responses include both `content` (JSON text) and `structuredContent` (dict); `api.py` deduplicates extracted `ui_card` dicts by canonical JSON fingerprint so mobile never renders duplicate cards.
4. **Agent Runtime Packaging:** `adk deploy agent_engine` reads `fitness_coach/requirements.txt` (not `pyproject.toml`), respects `fitness_coach/.ae_ignore`, and only copies `fitness_coach/`—copy `coach_guide.md` → `fitness_coach/_coach_guide_bundle.md` right before deploying and delete it afterward so `coach_guide.md` remains the sole committed copy.
5. **Expo SDK 58 + React 19 `Themed.tsx`:** Use `ComponentProps<typeof DefaultText>` (not `DefaultText['props']`) to satisfy TypeScript 6 strict mode.
6. **Agent Runtime Observability IAM:** Even with `google-adk[otel-gcp]` and `--otel_to_cloud`, the default Agent Runtime service account (`service-<PROJECT_NUMBER>@gcp-sa-aiplatform-re.iam.gserviceaccount.com`) needs `roles/cloudtrace.agent`, `roles/logging.logWriter`, and `roles/monitoring.metricWriter` granted on the project for spans and logs to populate Cloud Console's Agent Platform Traces view.
7. **NEVER copy localhost `MCP_SERVER_URL` into Agent Runtime deploys:** Local `fitness_coach/.env` uses `MCP_SERVER_URL=http://127.0.0.1:8000/mcp` for local dev. Always pass the live Cloud Run `https://<SERVICE_URL>/mcp/` URL (stored as `CLOUD_MCP_SERVER_URL` in local `.env` / `docs/LOCAL_ENV.md`) when building `--env_file` for `adk deploy agent_engine`—otherwise Agent Runtime hits `httpx2.ConnectError` trying to call localhost!
