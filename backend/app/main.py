from contextlib import asynccontextmanager
import os
import threading

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from google.api_core.exceptions import DeadlineExceeded, ResourceExhausted, RetryError, ServiceUnavailable
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.api import api_router
from app.core.config import get_settings
from app.core.firebase import initialize_firebase
from app.services.warmup_service import warm_public_caches


@asynccontextmanager
async def lifespan(app: FastAPI):
    initialize_firebase()
    if os.getenv("ENVIRONMENT") != "test":
        threading.Thread(target=warm_public_caches, name="startup-warmup", daemon=True).start()
    yield


settings = get_settings()

app = FastAPI(
    title=settings.app_name,
    lifespan=lifespan,
    docs_url="/docs" if settings.app_env != "production" else None,
    redoc_url="/redoc" if settings.app_env != "production" else None,
    openapi_url="/openapi.json" if settings.app_env != "production" else None,
)

@app.exception_handler(ServiceUnavailable)
@app.exception_handler(DeadlineExceeded)
@app.exception_handler(ResourceExhausted)
@app.exception_handler(RetryError)
async def storage_unavailable(request: Request, exc: Exception) -> JSONResponse:
    return JSONResponse({"detail": "Storage temporarily unavailable"}, status_code=503,
                        headers={"Retry-After": "5", "Cache-Control": "no-store"})


_origins = settings.cors_origins()
_is_wildcard = _origins == ["*"]

app.add_middleware(
    CORSMiddleware,
    allow_origins=_origins,
    allow_origin_regex=r"https?://(www\.)?nearmycolleges\.in" if not _is_wildcard else None,
    allow_credentials=not _is_wildcard,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/")
def read_root():
    return {"status": "NearMyColleges API is running smoothly!", "docs": "/docs"}

app.include_router(api_router, prefix="/api/v1")
