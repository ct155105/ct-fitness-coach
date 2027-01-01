# Architecture Decision Records (`docs/DECISIONS.md`)

> Append a short entry whenever a meaningful technical or product trade-off is decided so future agents do not accidentally undo deliberate choices.

## ADR-001: Dedicated GCP Project + `gcloud` CLI over Terraform (2026-12-31)
- **Decision:** Provisioned a fresh `ct-fitness-coach` GCP project with `(default)` Firestore Native (`nam5`, free tier) via `gcloud` CLI commands instead of Terraform.
- **Why:** Reusing the summer prototype's GCP project failed (deleted in the fall), and carrying `.tfstate` / Terraform modules for a single-user personal app violates the Epic 4 anti-over-engineering guardrail. Project-level isolation also keeps Firestore in the free tier.

## ADR-002: `google-cloud-firestore` Directly via ADC over `firebase-admin` (2026-12-31)
- **Decision:** Use `google-cloud-firestore` directly with lazy client initialization (`fitness_coach/services/firestore_client.py`).
- **Why:** Lighter dependency footprint, native ADC support locally and on Cloud Run, and zero Firebase app initialization boilerplate.

## ADR-003: Phase-Based Calorie Target & Embedded Daily Weight on `DailyLog` (2026-12-31)
- **Decision:** Model daily calorie targets via `phase` (`cut`/`maintenance`/`bulk`) + `target_calorie_delta` (`-500` during cut) applied to `calories_burned` (falling back to `2,600 kcal`), and store `weight_lb` directly on `daily_logs/{YYYY-MM-DD}`.
- **Why:** Static calorie targets didn't match Chris's actual cut/maintenance/bulk mental model, and keeping meals, macros, burn, steps, and morning weight in one date-keyed document makes Firestore inspection and Epic 3 weekly synthesis effortless.

## ADR-004: Monorepo Expo React Native (`mobile/`) with 4 Tabs & System-Adaptive Theme (2026-12-31)
- **Decision:** Build a native React Native (Expo SDK 58, TypeScript, Android-first for Pixel + Pixel Watch) app inside `mobile/` with 4 tabs (`Today`, `Workouts`, `Coach`, `Trends`), system-adaptive Light/Dark styling, and replace Epic 2's throwaway QC view with `mobile/` v0.1.
- **Why:** Unlocks native Android Health Connect for Pixel Watch later (avoiding 7-day OAuth Testing Mode token expiry) and EAS OTA updates; monorepo layout allows Epic 4 Software Factory PRs to update Python schemas, MCP tools, and mobile screens atomically.

## ADR-005: Unified Cloud Run (REST + Streamable HTTP MCP) + Vertex AI Agent Runtime (2026-12-31)
- **Decision:** Run ADK `root_agent` on **Vertex AI Agent Runtime** calling a unified **Cloud Run** FastAPI service over Streamable HTTP **MCP (`/mcp/`)**, while Cloud Run also serves `/api/*` for instant 1-tap mobile UX and `/api/chat` as a thin proxy to Agent Runtime.
- **Why:** Gives managed Agent Runtime sessions, Cloud Trace, and **Agent Runtime Playground** MCP testing while keeping `mobile/` pointed at a single HTTPS URL without exposing GCP IAM keys or duplicating Firestore/USDA credentials onto Agent Runtime.

## ADR-006: `gemini-4-neon` as Daily Driver & Native Component-Catalog Generative UI (2026-12-31)
- **Decision:** Default `root_agent` to `gemini-4-neon` (defer cost optimization to `gemini-helium` until needed) and use typed Pydantic `ui_card` payloads rendered as native React Native components (`mobile/src/components/cards/`).
- **Why:** Prioritizes reasoning quality over premature cost tuning; structured native cards beat sluggish, brittle WebView HTML and extend cleanly one card type per Epic 4 PR.

## ADR-007: Git-Checked-In Agent Context Stack + Docs-as-Code Gate (2026-12-31)
- **Decision:** Persist current architecture (`docs/ARCHITECTURE.md`), requirements (`docs/REQUIREMENTS.md`), ADRs (`docs/DECISIONS.md`), and handoff status (`docs/STATUS.md`) in git alongside `AGENTS.md` + `CLAUDE.md`, updated in the same commit/PR as code changes.
- **Why:** IDE/chat brain artifacts live outside git; checking concise living docs into the repo eliminates cross-session repo amnesia and equips any future agent or Software Factory runner to pick up cold in 30 seconds.

## ADR-008: Living Requirements Ledger (`docs/REQUIREMENTS.md`) as Eval Source of Truth (2027-01-01)
- **Decision:** Maintain a living `REQ-xxx` requirements ledger in `docs/REQUIREMENTS.md` linking every domain/UX requirement to acceptance criteria and its test/eval target.
- **Why:** Prevents ad-hoc feature requests from getting lost during mobile QA and directly seeds Epic 5's automated Vertex AI Runtime Eval suite with traceable, real-world test cases.
