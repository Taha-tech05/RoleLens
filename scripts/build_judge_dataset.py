"""Build the SYNTHETIC judge evaluation set (ground truth = code-based end-state checks)."""
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app.services.evaluation.dataset_builders import build_judge_dataset  # noqa: E402
from app.services.evaluation.labels import save_dataset, validate_dataset  # noqa: E402

from app.database import connection  # noqa: E402

tmp = Path(tempfile.mkdtemp(prefix="judge_ds_"))
connection.configure(f"sqlite:///{(tmp / 'scratch.db').as_posix()}")   # scratch DB: reset() records snapshots
connection.init_schema_for_tests()
ds = build_judge_dataset(tmp)
out = ROOT / "eval" / "datasets" / "judge" / f"judge_set_v{ds.version}.json"
save_dataset(ds, out)
print(out, validate_dataset(ds))
