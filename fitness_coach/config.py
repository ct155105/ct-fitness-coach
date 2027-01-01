"""Centralized environment configuration for ct-fitness-coach.

Reads from `fitness_coach/.env` via python-dotenv so every module loads
configuration consistently. Keeps `FIRESTORE_PROJECT_ID` separate from
`GOOGLE_CLOUD_PROJECT` so Cloud Run / Agent Runtime deployments (where the
platform can inject a numeric project number into GOOGLE_CLOUD_PROJECT) never
break Firestore resolution.
"""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

REPO_ROOT = Path(__file__).resolve().parent.parent
PACKAGE_DIR = Path(__file__).resolve().parent
COACH_GUIDE_PATH = REPO_ROOT / "coach_guide.md"
BUNDLED_COACH_GUIDE_PATH = PACKAGE_DIR / "_coach_guide_bundle.md"

load_dotenv(PACKAGE_DIR / ".env")

# Google Cloud / Vertex AI configuration
GOOGLE_CLOUD_PROJECT: str = os.getenv("GOOGLE_CLOUD_PROJECT", "")
GOOGLE_CLOUD_LOCATION: str = os.getenv("GOOGLE_CLOUD_LOCATION", "global")

# Firestore isolation configuration (dedicated ct-fitness-coach GCP project)
FIRESTORE_PROJECT_ID: str = os.getenv("FIRESTORE_PROJECT_ID", GOOGLE_CLOUD_PROJECT)
FIRESTORE_DATABASE: str = os.getenv("FIRESTORE_DATABASE", "(default)")
FIRESTORE_COLLECTION_PREFIX: str = os.getenv("FIRESTORE_COLLECTION_PREFIX", "")

# Model tiering (Gemini 4 elemental models) — Neon is the daily driver
COACHING_AGENT_MODEL: str = os.getenv("COACHING_AGENT_MODEL", "gemini-4-neon")
FAST_AGENT_MODEL: str = os.getenv("FAST_AGENT_MODEL", "gemini-helium")
FACTORY_AGENT_MODEL: str = os.getenv("FACTORY_AGENT_MODEL", "gemini-4-carbon")
ACTIVE_AGENT_MODEL: str = os.getenv("ACTIVE_AGENT_MODEL", COACHING_AGENT_MODEL)

# External APIs & MCP / Agent Runtime wiring
USDA_API_KEY: str = os.getenv("USDA_API_KEY", "")
MCP_SERVER_URL: str = os.getenv("MCP_SERVER_URL", "http://127.0.0.1:8000/mcp")
API_AUTH_TOKEN: str = os.getenv("API_AUTH_TOKEN", "")
AGENT_ENGINE_RESOURCE_NAME: str = os.getenv("AGENT_ENGINE_RESOURCE_NAME", "")
AGENT_ENGINE_LOCATION: str = os.getenv("AGENT_ENGINE_LOCATION", "us-central1")

# Domain baseline defaults (single-user baseline; coach_guide.md is source of truth)
LOCAL_TIMEZONE: str = os.getenv("LOCAL_TIMEZONE", "America/New_York")
DEFAULT_DAILY_CALORIE_TARGET: float = 2600.0
DEFAULT_DAILY_PROTEIN_MIN_G: float = 180.0
DEFAULT_DAILY_PROTEIN_MAX_G: float = 200.0
EARLY_PROTEIN_ANCHOR_MIN_G: float = 40.0
EARLY_PROTEIN_ANCHOR_MAX_G: float = 50.0
EARLY_PROTEIN_CUTOFF_HOUR: int = 12


def collection_name(base_name: str) -> str:
    """Applies the optional Firestore collection prefix."""
    return f"{FIRESTORE_COLLECTION_PREFIX}{base_name}"


DAILY_LOGS_COLLECTION: str = collection_name("daily_logs")
WORKOUTS_COLLECTION: str = collection_name("workouts")
STAPLES_COLLECTION: str = collection_name("staples")
