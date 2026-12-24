from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException, Response
from google.api_core.exceptions import GoogleAPIError
from google.auth.exceptions import GoogleAuthError
from app.repositories.firestore_client import get_firestore_client

from app.models.schemas.analytics import PublicStatsOut
from app.services.warmup_service import get_cached_public_stats, warm_public_caches

router = APIRouter()


@router.get("/health")
def health_check() -> dict:
    return {
        "status": "ok",
        "version": "1.0.0",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@router.get("/health/ready")
def readiness(response: Response) -> dict:
    response.headers["Cache-Control"] = "no-store"
    client = get_firestore_client()
    if client is None:
        return {"status": "ready", "storage": "memory"}
    try:
        client.collection("colleges").document("_readiness").get(retry=None, timeout=3)
    except (GoogleAPIError, GoogleAuthError) as exc:
        raise HTTPException(status_code=503, detail="Storage temporarily unavailable") from exc
    return {"status": "ready", "storage": "firestore"}


@router.get("/health/stats", response_model=PublicStatsOut)
def public_stats(response: Response) -> PublicStatsOut:
    response.headers["Cache-Control"] = "public, max-age=60, stale-while-revalidate=300"
    return get_cached_public_stats()


@router.get("/health/warm")
def warm_caches(response: Response) -> dict:
    """Keep-alive and cache-warming endpoint for uptime monitors and cron jobs."""
    response.headers["Cache-Control"] = "no-store"
    warmed = warm_public_caches()
    return {
        "status": "ok",
        "warmed": warmed,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
