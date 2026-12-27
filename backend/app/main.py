"""FastAPI entrypoint for the Intelligent Kubernetes Operations Platform."""

from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api import (
    routes_approvals,
    routes_cluster,
    routes_health,
    routes_history,
    routes_workflows,
)
from app.config import get_settings
from app.database.session import init_db
from app.logging_config import configure_logging

settings = get_settings()
configure_logging(settings.log_level)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    logger.info(
        "Starting %s (env=%s, k8s_mode=%s, ai_provider=%s, allowed_ns=%s)",
        settings.app_name,
        settings.app_env,
        settings.k8s_mode,
        settings.ai_provider,
        settings.allowed_namespace_list,
    )
    init_db()
    yield
    logger.info("Shutting down %s", settings.app_name)


app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    description=(
        "AI-powered Kubernetes operations assistant with six specialized agents, "
        "LangGraph orchestration, strict RBAC & policy validation, human approval, "
        "controlled remediation, and post-change verification."
    ),
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.exception("Unhandled error on %s %s: %s", request.method, request.url.path, exc)
    return JSONResponse(
        status_code=500,
        content={"detail": "An internal server error occurred. Check backend logs for details."},
    )


app.include_router(routes_health.router)
app.include_router(routes_cluster.router)
app.include_router(routes_workflows.router)
app.include_router(routes_approvals.router)
app.include_router(routes_history.router)


@app.get("/")
def root():
    return {
        "name": settings.app_name,
        "version": "1.0.0",
        "docs": "/docs",
        "health": "/api/health",
    }
