import logging
import os
from typing import Optional

from fastapi import HTTPException
from google.cloud import firestore

from app.core.config import get_settings

logger = logging.getLogger(__name__)

# Global client singleton cache
_firestore_client: Optional[firestore.Client] = None


def get_firestore_client() -> Optional[firestore.Client]:
    local_mode = get_settings().app_env.lower() in {"development", "local", "test"}
    if local_mode and os.getenv("ENVIRONMENT") == "test":
        return None
    global _firestore_client
    if _firestore_client is None:
        try:
            from firebase_admin import firestore as fa_firestore
            _firestore_client = fa_firestore.client()
            logger.info("[Firestore] Successfully initialized global client singleton.")
        except Exception as e:
            logger.error("[Firestore] Failed to initialize global client singleton: %s", e)
            if not local_mode:
                raise HTTPException(status_code=503, detail="Storage temporarily unavailable") from e
            return None
    return _firestore_client
