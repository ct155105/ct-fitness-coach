"""Thin ADC-backed Cloud Firestore client (Layer 1 — zero ADK imports).

Uses `google-cloud-firestore` directly via Application Default Credentials
targeting the isolated `FIRESTORE_DATABASE` configured in `config.py`.
The client is lazily initialized so importing this module during offline unit
tests never makes network or credential calls.
"""

from __future__ import annotations

from google.cloud import firestore

from fitness_coach import config
from fitness_coach.models import DailyLog, StapleItem, WorkoutSession

_client: firestore.Client | None = None


def get_firestore_client() -> firestore.Client:
    """Returns a lazily initialized Firestore client authenticated via ADC."""
    global _client
    if _client is None:
        if not config.FIRESTORE_PROJECT_ID:
            raise RuntimeError(
                "FIRESTORE_PROJECT_ID (or GOOGLE_CLOUD_PROJECT) must be set "
                "in fitness_coach/.env or the environment."
            )
        _client = firestore.Client(
            project=config.FIRESTORE_PROJECT_ID,
            database=config.FIRESTORE_DATABASE,
        )
    return _client


# --- daily_logs ---


def save_daily_log(log: DailyLog, client: firestore.Client | None = None) -> DailyLog:
    """Persists a DailyLog document keyed by its ISO date."""
    db = client or get_firestore_client()
    payload = log.to_firestore()
    db.collection(config.DAILY_LOGS_COLLECTION).document(log.date).set(payload)
    return log


def get_daily_log(
    log_date: str, client: firestore.Client | None = None
) -> DailyLog | None:
    """Fetches a DailyLog document by ISO date, or returns None if absent."""
    db = client or get_firestore_client()
    snap = db.collection(config.DAILY_LOGS_COLLECTION).document(log_date).get()
    if not snap.exists:
        return None
    return DailyLog.from_firestore(snap.to_dict())


def delete_daily_log(log_date: str, client: firestore.Client | None = None) -> None:
    """Deletes a DailyLog document by ISO date."""
    db = client or get_firestore_client()
    db.collection(config.DAILY_LOGS_COLLECTION).document(log_date).delete()


# --- workouts ---


def save_workout(
    workout: WorkoutSession, client: firestore.Client | None = None
) -> WorkoutSession:
    """Persists a WorkoutSession document keyed by its id."""
    db = client or get_firestore_client()
    db.collection(config.WORKOUTS_COLLECTION).document(workout.id).set(
        workout.to_firestore()
    )
    return workout


def get_workout(
    workout_id: str, client: firestore.Client | None = None
) -> WorkoutSession | None:
    """Fetches a WorkoutSession document by id, or returns None if absent."""
    db = client or get_firestore_client()
    snap = db.collection(config.WORKOUTS_COLLECTION).document(workout_id).get()
    if not snap.exists:
        return None
    return WorkoutSession.from_firestore(snap.to_dict())


def delete_workout(workout_id: str, client: firestore.Client | None = None) -> None:
    """Deletes a WorkoutSession document by id."""
    db = client or get_firestore_client()
    db.collection(config.WORKOUTS_COLLECTION).document(workout_id).delete()


def list_recent_workouts(
    limit: int = 20, client: firestore.Client | None = None
) -> list[WorkoutSession]:
    """Lists recent WorkoutSession documents ordered newest-first."""
    db = client or get_firestore_client()
    docs = (
        db.collection(config.WORKOUTS_COLLECTION)
        .order_by("created_at", direction=firestore.Query.DESCENDING)
        .limit(limit)
        .stream()
    )
    return [WorkoutSession.from_firestore(doc.to_dict()) for doc in docs if doc.exists]


# --- staples ---


def save_staple(
    staple: StapleItem, client: firestore.Client | None = None
) -> StapleItem:
    """Persists a verified StapleItem document keyed by its slug id."""
    db = client or get_firestore_client()
    db.collection(config.STAPLES_COLLECTION).document(staple.id).set(
        staple.to_firestore()
    )
    return staple


def get_staple(
    staple_id: str, client: firestore.Client | None = None
) -> StapleItem | None:
    """Fetches a StapleItem document by slug id, or returns None if absent."""
    db = client or get_firestore_client()
    snap = db.collection(config.STAPLES_COLLECTION).document(staple_id).get()
    if not snap.exists:
        return None
    return StapleItem.from_firestore(snap.to_dict())


def list_staples(client: firestore.Client | None = None) -> list[StapleItem]:
    """Lists all configured StapleItem templates sorted by name."""
    db = client or get_firestore_client()
    docs = db.collection(config.STAPLES_COLLECTION).stream()
    items = [StapleItem.from_firestore(doc.to_dict()) for doc in docs if doc.exists]
    return sorted(items, key=lambda item: item.name.lower())


def delete_staple(staple_id: str, client: firestore.Client | None = None) -> None:
    """Deletes a StapleItem document by slug id."""
    db = client or get_firestore_client()
    db.collection(config.STAPLES_COLLECTION).document(staple_id).delete()
