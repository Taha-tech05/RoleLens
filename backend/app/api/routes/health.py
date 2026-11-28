from fastapi import APIRouter
from sqlalchemy import text

from app.core.config import get_settings
from app.database.connection import get_engine

router = APIRouter(tags=["health"])


@router.get("/health")
def health():
    s = get_settings()
    try:
        with get_engine().connect() as c:
            c.execute(text("SELECT 1"))
        db = "ok"
    except Exception as exc:  # report, never crash the health check
        db = f"error: {type(exc).__name__}"
    return {"status": "ok" if db == "ok" else "degraded", "database": db, "version": s.app_version,
            "environment": s.environment, "llm_provider": s.llm_provider}
