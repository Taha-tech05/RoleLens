"""Load the committed (SYNTHETIC) evaluation datasets into the evaluation_items table."""
from _boot import boot

boot()
from app.database.seed import seed_all_datasets  # noqa: E402

print(seed_all_datasets())
