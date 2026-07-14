"""FastAPI main application module — API + WebSocket only (React SPA is the UI)."""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from src.web.config import settings
from src.web.auth.router import router as auth_router
from src.web.auth.oauth import router as oauth_router
from src.web.routers.users import router as users_router
from src.web.routers.admin import router as admin_router
from src.web.routers.recommendations import router as recommendations_router
from src.web.routers.teams import router as teams_router
from src.web.routers.projects import router as projects_router, router_v2 as projects_router_v2
from src.web.routers.github import router as github_router
from src.web.routers.copilot import router as copilot_router
from src.web.routers.matching import router as matching_router
from src.web.sync.websocket import router as ws_router

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("HackFlowWeb")


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings.validate_for_runtime()
    logger.info(
        "HackFlow API starting (env=%s, frontend=%s)",
        settings.ENVIRONMENT,
        settings.FRONTEND_URL,
    )
    yield
    logger.info("HackFlow API shutting down")


_docs_url = "/docs" if settings.ENABLE_DOCS else None
_redoc_url = "/redoc" if settings.ENABLE_DOCS else None
_openapi_url = "/openapi.json" if settings.ENABLE_DOCS else None

app = FastAPI(
    title="HackFlow API",
    description="Secure authentication, collaboration workspace, and recommendation system.",
    version="1.0.0",
    lifespan=lifespan,
    docs_url=_docs_url,
    redoc_url=_redoc_url,
    openapi_url=_openapi_url,
)

# CORS — explicit origins required when credentials (cookies) are used
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-XSS-Protection"] = "1; mode=block"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    if settings.is_production:
        response.headers["Strict-Transport-Security"] = (
            "max-age=31536000; includeSubDomains"
        )
    return response


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    """Avoid leaking stack traces for unexpected errors.

    Re-delegate known FastAPI errors with their original status codes.
    """
    if isinstance(exc, HTTPException):
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})
    if isinstance(exc, RequestValidationError):
        return JSONResponse(status_code=422, content={"detail": exc.errors()})
    logger.exception("Unhandled error on %s %s", request.method, request.url.path)
    detail = str(exc) if not settings.is_production else "Internal server error"
    return JSONResponse(status_code=500, content={"detail": detail})


# API routers
app.include_router(auth_router, prefix="/api/v1")
app.include_router(oauth_router, prefix="/api/v1/auth")
app.include_router(users_router, prefix="/api/v1")
app.include_router(admin_router, prefix="/api/v1")
app.include_router(recommendations_router, prefix="/api/v1")
app.include_router(teams_router, prefix="/api/v1")
app.include_router(projects_router, prefix="/api/v1")
app.include_router(github_router, prefix="/api/v1")
app.include_router(projects_router_v2)
app.include_router(copilot_router)
app.include_router(matching_router)
app.include_router(ws_router)


@app.get("/health", tags=["Health"])
def health_check():
    """Liveness probe for load balancers and local checks."""
    return {"status": "ok", "environment": settings.ENVIRONMENT}
