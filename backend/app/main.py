"""RoleLens backend entrypoint (A1)."""
from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes import (dashboards, evaluation, experiments, findings, health, labels, outcomes, persona_specs, personas, runs, tasks,
                            traces, ux_agent)
from app.core.config import get_settings
from app.core.logging import configure_logging, get_logger

log = get_logger("rolelens.api")


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging()
    app = FastAPI(title=settings.app_name, version=settings.app_version,
                  description="RoleLens research backend: Persona Engine, persona agents, experiment runner.")
    app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origin_list, allow_methods=["*"],
                       allow_headers=["*"])

    @app.exception_handler(RequestValidationError)
    async def _validation(_: Request, exc: RequestValidationError):
        return JSONResponse(status_code=422, content={"error": "validation_error", "detail": exc.errors()})

    @app.exception_handler(Exception)
    async def _unhandled(_: Request, exc: Exception):
        log.error("unhandled_error", exc_info=exc)
        return JSONResponse(status_code=500, content={"error": "internal_error", "detail": type(exc).__name__})

    @app.on_event("startup")
    def _warm_report_cache() -> None:
        """Pre-compute the slow report summaries in the background so the first visit to Results is not the slow one."""
        import threading

        def work() -> None:
            try:
                evaluation.summary(None)
                evaluation.robustness()
            except Exception as exc:  # a cold cache is only slower, never wrong
                log.warning("cache_warmup_failed", extra={"error": type(exc).__name__})
        threading.Thread(target=work, daemon=True).start()

    for r in (health, dashboards, evaluation, tasks, personas, persona_specs, runs, experiments, traces, outcomes, labels, findings,
              ux_agent):
        app.include_router(r.router)
    return app


app = create_app()
