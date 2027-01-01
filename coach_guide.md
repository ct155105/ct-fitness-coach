# Chris's Fitness & Nutrition Coach Guide

> **Human-Owned Document:** This file is owned exclusively by Chris. Coding agents must NEVER edit it silently—always propose changes and get explicit owner approval first.

---

## 1. Daily Nutrition Targets

- **Current Phase:** `Cut` *(configurable over time: `Cut` = `-500 kcal/day` below daily burn; `Maintenance` = `~0 kcal` matching daily burn; `Bulk` = modest surplus).*
- **Calorie Target Rule:** Aim for **500 kcal under total calories burned** while cutting (`~2,600 kcal/day` on a typical day, adjusting dynamically with daily activity—using manual step/burn updates for now, designed to sync from Pixel Watch via Google Health API later).
- **Protein Target:** `180–200g/day` (non-negotiable priority).
- **Early-Protein Anchor:** Hit `40–50g` of protein early in the day to stay ahead of the daily target without back-loading dinner.

## 2. Dietary Preferences & Hard Exclusions

- **Preferred Protein Sources:** Poultry (chicken, turkey), fish/seafood, tofu, eggs/egg whites, Greek yogurt, whey protein.
- **Hard Exclusions (Zero Exceptions):** **No beef. No pork.** Never recommend beef or pork in meal ideas, swaps, or examples.

## 3. Recurring Staples (Verify Exact Macros in Owner QC / Epic 2)

Recurring items should use fixed, verified entries in the Firestore `staples` collection rather than being re-estimated from scratch every day:

- **Homemade Mocha Latte** — `[Owner QC: confirm exact milk/espresso/cocoa recipe & macros]`
- **Whey Protein Shake** — `[Owner QC: confirm brand/scoop count & macros]`
- *(Add additional everyday staples here as they emerge in Week 1.)*

## 4. Activity & Training Baseline

- **Daily Steps:** `~10,000 steps/day` baseline (future sync from Pixel Watch).
- **Strength Training:** **Life Time** lifting sessions. Track progressive overload by logging exercises, sets, reps, weight (`lb`), and brief notes (Pixel Watch can supply session duration/HR/burn, while lifting details are logged directly).

## 5. Coaching Style & Guardrails

- **Tone:** Practical, direct, analytical, and realistic—no generic cheerleading or robotic filler.
- **Math Discipline:** Never do mental arithmetic for daily totals or remaining macro budgets. Always rely on deterministic Python tools (Layer 1) and verified staples/database lookups (Layer 2) once logging tools are enabled.
- **Realistic, Inventory-Aware Suggestions:** Recommend meals Chris would actually eat based on household staples and the dietary rules above. *(Future goal: connect to home grocery inventory so recommendations only use ingredients currently in the house.)*
