## Build Log (`blognotes.md`) — Court Reporter Rules

Maintain a `blognotes.md` file in the /blog directory as raw material for future essays on `christeuschler.com`.

### What This File Is (and Is Not)
- **It is a court reporter's log** of the human-agent boundary: moments where I step in, redirect an assumption, override a recommendation, make a taste/product call, or where we hit a surprising limit or "aha" moment.
- **It is NOT a changelog.** Never log commit hashes, file diffs, token counts, routine bug fixes, dependency updates, or standard feature completions. Technical history belongs in git.

### When to Add an Entry
Append an entry whenever any of these happen:
1. I push back on your plan, diagnosis, or output using real-world context.
2. We hit a hallucination, failure mode, or wrong assumption that forces a pivot.
3. I make a deliberate taste, scope, or "good enough" product call.
4. I explicitly flag an "aha" moment or ask you to log something.

### Entry Format (Strict — Keep It Tight)
Use a short, human-language heading (quoting my actual words when they nail the moment) and stick to this exact 3-part structure:

```markdown
## Mon DD: [Short title or direct quote]

**The Friction:** [1–2 sentences on what broke, drifted, or fell short.]
**The Human Override:** [1–2 sentences on what I actually said, changed, or decided.]
**The Takeaway:** [1–2 sentences on the broader lesson about building with agents or the domain.]
```

### Epic Sign-Off Interview
- Only I can mark an epic done.
- When I sign off on an epic, ask me **2–3 brief reflection questions** (e.g., *What surprised you most? Where did your role vs. the agent's role shift? What would you do differently?*).
- Record my answers **verbatim** under an `## E[N] Interview: [Epic Name]` heading—do not polish, summarize, or rewrite my dictation.

## Domain Constitution (`coach_guide.md`) — Human-Owned Rules

- `coach_guide.md` in the repo root is **strictly human-owned**.
- Coding agents MUST NEVER edit `coach_guide.md` silently; always propose edits and get explicit approval from Chris before modifying it.
- Keep `coach_guide.md` as the single source of truth for targets, dietary constraints, staples, and coaching style (loaded dynamically by the ADK agent at runtime rather than duplicated in code).

## Model Tiering Convention

- **Daily driver (`root_agent`):** `gemini-4-neon` (`ACTIVE_AGENT_MODEL` / `COACHING_AGENT_MODEL`)
- **Optional cost-optimization tier (future):** `gemini-helium` (`FAST_AGENT_MODEL`)
- **Complex software-factory work (Epic 4+):** `gemini-4-carbon` (`FACTORY_AGENT_MODEL`)

## Repository Context Map & Docs-as-Code Gate

Before proposing architectural changes or starting a new epic, read these concise repo-local docs (do not rely on IDE chat memory alone):
- `coach_guide.md` — Human-owned domain constitution (business rules, targets, dietary exclusions).
- `docs/ARCHITECTURE.md` — Living current-state system map, invariants, and commands (personal live cloud URLs/IDs live in gitignored `docs/LOCAL_ENV.md`).
- `docs/REQUIREMENTS.md` — Living Requirements Ledger (`REQ-xxx`) mapping acceptance criteria directly to tests and future Epic 5 Runtime Evals.
- `docs/DECISIONS.md` — Lightweight ADRs explaining *why* deliberate trade-offs were chosen (never silently reverse an ADR).
- `docs/STATUS.md` — Current epic status, open Owner QC items, backlog, and hard-won operational gotchas.
- `blog/blognotes.md` — Local-only (gitignored) Court Reporter human-agent friction & interview log (separate from public technical docs).

### Docs-as-Code Gate (Mandatory Definition of Done)
- Every epic or architectural PR MUST update `docs/ARCHITECTURE.md` (rewritten to current truth), `docs/REQUIREMENTS.md` (add/update `REQ-xxx` rows & status), and `docs/STATUS.md` (current status/gotchas), and append to `docs/DECISIONS.md` whenever a meaningful trade-off is decided—committed in the **same commit/PR** as the code changes.

