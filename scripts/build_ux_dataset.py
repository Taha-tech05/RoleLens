"""Build the SYNTHETIC UX-critique evaluation set (generated mock apps + screenshots)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app.services.evaluation.dataset_builders import build_ux_dataset  # noqa: E402
from app.services.evaluation.labels import save_dataset, validate_dataset  # noqa: E402

base = ROOT / "eval" / "datasets" / "ux_critique"
ds = build_ux_dataset(base)
out = base / f"ux_critique_set_v{ds.version}.json"
save_dataset(ds, out)
print(out, validate_dataset(ds))
