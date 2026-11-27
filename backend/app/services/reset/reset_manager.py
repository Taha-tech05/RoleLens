"""reset(dashboard): restore snapshot, clear sessions/caches, fresh Playwright context, hash the start state (A2)."""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from datetime import datetime, timezone

from app.core.logging import get_logger
from app.database.connection import session_scope
from app.database.models import Run
from app.services.browser.dashboard_adapter import DashboardAdapter, get_dashboard
from app.services.browser.playwright_manager import PlaywrightManager
from app.services.reset.database_snapshot import register_snapshot
from app.services.reset.state_hasher import compute_state

log = get_logger("rolelens.reset")


@dataclass
class ResetResult:
    dashboard: str
    context: object
    page: object
    initial_state_hash: str
    table_hashes: dict[str, str]
    dom_hash: str
    metadata: dict = field(default_factory=dict)

    def close(self) -> None:
        try:
            self.context.close()
        except Exception:
            pass


class ResetManager:
    def __init__(self, pw: PlaywrightManager, adapter_lookup=get_dashboard):
        self.pw = pw
        self.lookup = adapter_lookup
        self._last: ResetResult | None = None

    def reset(self, dashboard: str | DashboardAdapter, role: str = "patient", run_id: str | None = None) -> ResetResult:
        t0 = time.perf_counter()
        adapter = dashboard if isinstance(dashboard, DashboardAdapter) else self.lookup(dashboard)
        if self._last is not None:            # never reuse the previous browser context
            self._last.close()
            self._last = None
        adapter.ensure_running()
        adapter.restore_snapshot()            # 2. restore approved seed snapshot
        adapter.clear_sessions()              # 3. server-side sessions
        adapter.clear_caches()                # 4. caches (where supported)
        ctx = self.pw.new_context()           # 5/6. fresh context: no cookies, no storage
        adapter.prepare_context(ctx, role)
        page = ctx.new_page()
        page.goto(adapter.initial_url(role), wait_until="load")   # 7. open initial page
        dom = page.content()                  # 8. initial DOM
        state = compute_state(adapter.table_hashes(), dom)         # 9/10. table hashes + combined hash
        snapshot_id = register_snapshot(adapter.name, adapter.snapshot_label, adapter.snapshot_source,
                                        is_synthetic_fixture=adapter.is_fixture)
        meta = {"context_id": getattr(ctx, "rolelens_context_id", None), "snapshot_id": snapshot_id,
                "reset_at": datetime.now(timezone.utc).isoformat(), "initial_url": page.url,
                "table_hashes": state["table_hashes"], "dom_hash": state["dom_hash"],
                "duration_ms": round((time.perf_counter() - t0) * 1000, 1), **adapter.metadata()}
        res = ResetResult(adapter.name, ctx, page, state["initial_state_hash"], state["table_hashes"],
                          state["dom_hash"], meta)
        self._last = res
        if run_id:                            # 11. persist against the run
            with session_scope() as s:
                r = s.get(Run, run_id)
                if r is not None:
                    r.initial_state_hash, r.reset_metadata = res.initial_state_hash, meta
        log.info("reset_done", extra={"dashboard": adapter.name, "hash": res.initial_state_hash[:12], "run_id": run_id})
        return res

    def close(self) -> None:
        if self._last is not None:
            self._last.close()
            self._last = None
