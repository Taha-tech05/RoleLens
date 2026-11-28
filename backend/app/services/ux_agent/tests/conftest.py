"""Isolated environment for the T6 UX agent service tests.

Run explicitly from ``backend``::

    python -m pytest app/services/ux_agent/tests -q

The shared ``backend/tests/conftest.py`` is not on this directory's conftest path,
so this module repeats the minimal setup: temp SQLite + artifacts, mock LLM, and a
per-test fresh schema.
"""
import os
import tempfile
from pathlib import Path

import pytest

_tmp = tempfile.mkdtemp(prefix="rolelens_ux_test_")
TEST_DB_URL = f"sqlite:///{(Path(_tmp) / 'ux_test.db').as_posix()}"
os.environ["DATABASE_URL"] = TEST_DB_URL
os.environ["ARTIFACTS_DIR"] = str(Path(_tmp) / "artifacts")
os.environ["LLM_PROVIDER"] = "mock"
os.environ["LLM_MODEL"] = "mock-model"
os.environ["OPENAI_API_KEY"] = ""
os.environ["OPENAI_BASE_URL"] = ""
os.environ["ENVIRONMENT"] = "test"

from app.core.config import reset_settings_cache  # noqa: E402

reset_settings_cache()

from app.database import connection  # noqa: E402
from app.database.models import Base  # noqa: E402

# Import the service-local table module so KBChunkRow registers on Base before create_all.
from app.services.ux_agent import db as ux_db  # noqa: E402,F401


@pytest.fixture()
def db():
    """Fresh schema per test on the temp SQLite file."""
    eng = connection.configure(TEST_DB_URL)
    Base.metadata.drop_all(eng)
    Base.metadata.create_all(eng)
    yield eng
