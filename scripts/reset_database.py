"""Run reset() N times against a dashboard and print the initial-state hashes (A2 demo).

Default uses the SYNTHETIC fixture dashboard. Real dashboards: configure backend/config/dashboards.json.
"""
import argparse
import tempfile
from pathlib import Path

from _boot import boot

ap = argparse.ArgumentParser()
ap.add_argument("--dashboard", default="synthetic_clinic")
ap.add_argument("--times", type=int, default=10)
ap.add_argument("--role", default="patient")
a = ap.parse_args()
boot()

from app.services.browser.playwright_manager import PlaywrightManager  # noqa: E402
from app.services.dashboards.fixture_loader import load_fixture  # noqa: E402
from app.services.reset.reset_manager import ResetManager  # noqa: E402

adapter = None
if a.dashboard == "synthetic_clinic":
    adapter = load_fixture(Path(tempfile.mkdtemp(prefix="clinic_")))
    print("NOTE: using the SYNTHETIC FIXTURE dashboard (not Dashboard A/B).")
pw = PlaywrightManager().start()
rm = ResetManager(pw)
hashes = []
for i in range(a.times):
    r = rm.reset(adapter or a.dashboard, role=a.role)
    hashes.append(r.initial_state_hash)
    print(f"reset {i + 1:2d}: context={r.metadata['context_id']:>3} hash={r.initial_state_hash[:16]}... ({r.metadata['duration_ms']} ms)")
rm.close()
pw.close()
if adapter:
    adapter.stop()
print("ALL IDENTICAL" if len(set(hashes)) == 1 else "MISMATCH!", f"({len(set(hashes))} distinct hash(es) over {len(hashes)} resets)")
