import asyncio
import logging
from contextlib import asynccontextmanager, suppress

from fastapi import Depends, FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.api.router import router
from app.core.config import settings
from app.core.deps import get_db
from app.services.maintenance import scheduler_loop

logging.basicConfig(level=settings.log_level.upper(), format="%(asctime)s %(levelname)s %(name)s %(message)s")
logger = logging.getLogger("profix")


@asynccontextmanager
async def lifespan(_: FastAPI):
    logger.info("Starting %s (%s)", settings.app_name, settings.app_env)
    if settings.app_env == "production" and not settings.smtp_host:
        logger.warning("SMTP_HOST vide : les e-mails (mot de passe oublié) ne seront pas envoyés")
    if settings.app_env == "production" and not settings.legal_identity_configured:
        logger.warning("Mentions légales (COMPANY_NAME/NIF/ADDRESS) absentes : l'émission de factures sera refusée")
    task = asyncio.create_task(scheduler_loop()) if settings.scheduler_enabled else None
    yield
    if task:
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task
    logger.info("Stopping %s", settings.app_name)


app = FastAPI(
    title=settings.app_name,
    version="1.0.0-rc1",
    description="Gestion opérationnelle de maintenance frigorifique pour commerces professionnels.",
    docs_url="/api/docs" if settings.app_env != "production" else None,
    redoc_url="/api/redoc" if settings.app_env != "production" else None,
    openapi_url="/api/openapi.json" if settings.app_env != "production" else None,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origin_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization", "X-Requested-With"],
)


def _apply_security_headers(response):
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Permitted-Cross-Domain-Policies"] = "none"
    response.headers["Cross-Origin-Resource-Policy"] = "same-site"
    response.headers["Content-Security-Policy"] = "default-src 'self'; base-uri 'self'; object-src 'none'; frame-ancestors 'none'; form-action 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; script-src 'self'; connect-src 'self'"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    if settings.app_env == "production":
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    return response


@app.middleware("http")
async def security_headers_and_csrf(request: Request, call_next):
    if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
        origin = request.headers.get("origin")
        is_login = request.url.path.endswith("/auth/login")
        has_session_cookie = bool(request.cookies.get("profix_session"))
        if ((is_login or has_session_cookie) and (not origin or origin not in settings.allowed_origin_list)) or (origin and origin not in settings.allowed_origin_list):
            return _apply_security_headers(JSONResponse(status_code=403, content={"detail": "Origine de requête non autorisée"}))
    return _apply_security_headers(await call_next(request))


@app.get("/health/live", tags=["health"])
def live_health():
    return {"status": "ok", "service": "profix-froid-api"}


@app.get("/health/ready", tags=["health"])
def ready_health(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
    except SQLAlchemyError:
        return JSONResponse(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, content={"status": "unavailable", "database": "down"})
    return {"status": "ready", "database": "ok"}


app.include_router(router, prefix=settings.api_v1_prefix)
