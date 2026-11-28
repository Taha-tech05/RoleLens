"""Fill cost_usd for stored model calls that were logged BEFORE a price was configured (never overwrites a known cost).

Costs are derived only from the stored token counts and llm_pricing.json; calls whose tokens are estimates keep that flag.
Run totals (runs.total_cost) are recomputed from the calls of the run's latest attempt only when every call has a price.
  python scripts/backfill_costs.py [--dry-run]
"""
import argparse

from _boot import boot

ap = argparse.ArgumentParser()
ap.add_argument("--dry-run", action="store_true")
a = ap.parse_args()
boot()

from sqlalchemy import func  # noqa: E402

from app.core.config import get_settings  # noqa: E402
from app.database.connection import session_scope  # noqa: E402
from app.database.models import LLMCall, Run  # noqa: E402
from app.services.llm.cost_tracker import CostTracker  # noqa: E402

tracker = CostTracker(get_settings().llm_pricing_file)
filled = skipped = 0
with session_scope() as s:
    for c in s.query(LLMCall).filter(LLMCall.cost_usd.is_(None), LLMCall.status == "ok").all():
        cost, basis = tracker.estimate(c.model, c.input_tokens, c.output_tokens)
        if cost is None:
            skipped += 1
            continue
        if not a.dry_run:
            c.cost_usd, c.cost_basis = cost, basis + " (backfilled)"
        filled += 1
    s.flush()
    runs_done = 0
    if not a.dry_run:
        for r in s.query(Run).filter(Run.status == "completed", Run.total_cost.is_(None)).all():
            att = s.query(func.max(LLMCall.attempt)).filter(LLMCall.run_id == r.run_id, LLMCall.status == "ok").scalar()   # latest attempt that produced replies
            calls = s.query(LLMCall).filter(LLMCall.run_id == r.run_id, LLMCall.attempt == att, LLMCall.status == "ok").all()
            if calls and all(c.cost_usd is not None for c in calls):
                r.total_cost = sum(c.cost_usd for c in calls)
                runs_done += 1
print(f"calls priced: {filled}, skipped (no price/tokens): {skipped}, run totals set: {runs_done if not a.dry_run else 'dry-run'}")
