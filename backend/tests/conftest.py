import os
import tempfile
from pathlib import Path

import pytest

_tmp = tempfile.mkdtemp(prefix="rolelens_test_")
# TEST_DATABASE_URL lets the suite run on PostgreSQL (use a scratch schema!); default is a temp SQLite file.
TEST_DB_URL = os.environ.get("TEST_DATABASE_URL") or f"sqlite:///{(Path(_tmp) / 'test.db').as_posix()}"
os.environ["DATABASE_URL"] = TEST_DB_URL
os.environ["ARTIFACTS_DIR"] = str(Path(_tmp) / "artifacts")
os.environ["LLM_PROVIDER"] = "mock"          # tests never call a real model, whatever .env says
os.environ["LLM_MODEL"] = "mock-model"
os.environ["OPENAI_API_KEY"] = ""
os.environ["OPENAI_BASE_URL"] = ""
os.environ["ENVIRONMENT"] = "test"

from app.core.config import reset_settings_cache  # noqa: E402
reset_settings_cache()

from app.database import connection  # noqa: E402
from app.database.models import Base  # noqa: E402


@pytest.fixture()
def db():
    """Fresh schema per test."""
    eng = connection.configure(TEST_DB_URL)
    if eng.dialect.name == "postgresql":
        # SAFETY: the suite drops every table. Never run it outside a dedicated scratch database/schema.
        # (Supabase's pooler ignores the search_path startup option, so verify the schema we really landed in.)
        from sqlalchemy import text
        with eng.connect() as c:
            schema = c.execute(text("select current_schema()")).scalar()
        if schema != "rl_test":
            pytest.exit(f"refusing to run destructive tests on PostgreSQL schema {schema!r}", returncode=2)
    Base.metadata.drop_all(eng)
    Base.metadata.create_all(eng)
    yield eng


@pytest.fixture(scope="session")
def tmp_artifacts():
    return Path(_tmp) / "artifacts"
