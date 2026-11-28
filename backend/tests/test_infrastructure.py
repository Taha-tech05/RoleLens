"""A1: health endpoint, DB, migrations, LLM mock + call logging."""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import inspect

from app.database.connection import session_scope
from app.database.models import LLMCall
from app.main import app
from app.services.llm.client import LLMClient
from app.services.llm.cost_tracker import CostTracker
from app.services.llm.providers.base import ProviderResult
from app.services.llm.providers.mock import MockProvider

REQUIRED = {"runs", "trace_steps", "tasks", "personas", "findings", "labels", "llm_calls", "experiments",
            "snapshots", "evaluation_items", "persona_engine_configs"}


def test_health(db):
    r = TestClient(app).get("/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok" and body["database"] == "ok"
    assert {"version", "environment"} <= set(body)


def test_tables_exist(db):
    assert REQUIRED <= set(inspect(db).get_table_names())


def test_alembic_migration_creates_all_tables(tmp_path):
    url = f"sqlite:///{(tmp_path / 'mig.db').as_posix()}"
    env = {**os.environ, "DATABASE_URL": url}
    backend = Path(__file__).resolve().parents[1]
    r = subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], cwd=backend, env=env,
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    from sqlalchemy import create_engine
    assert REQUIRED <= set(inspect(create_engine(url)).get_table_names())


def test_llm_mock_and_logging(db):
    prov = MockProvider(handler=lambda s, m: json.dumps({"echo": m[-1]["content"]}))
    client = LLMClient(provider=prov, cost_tracker=CostTracker(pricing={"mock-model": {"input_per_mtok": 1.0,
                                                                                         "output_per_mtok": 2.0}}))
    res = client.complete(system="sys", messages=[{"role": "user", "content": "hello"}],
                          component="test", run_id=None)
    assert json.loads(res.text)["echo"] == "hello"
    assert res.tokens_source == "estimated"          # mock gives no usage -> flagged estimate
    with session_scope() as s:
        row = s.query(LLMCall).one()
        assert row.component == "test" and row.model == "mock-model" and row.status == "ok"
        assert row.tokens_source == "estimated" and row.latency_ms >= 0 and row.cost_usd is not None


def test_provider_reported_tokens_are_marked_provider(db):
    class P:
        name = "fake"
        def complete(self, **kw):
            return ProviderResult(text="x", input_tokens=11, output_tokens=7, model_version="v9")
    res = LLMClient(provider=P(), cost_tracker=CostTracker(pricing={})).complete(
        system="s", messages=[{"role": "user", "content": "q"}], component="t")
    assert (res.input_tokens, res.output_tokens, res.tokens_source) == (11, 7, "provider")
    assert res.cost_usd is None                        # unknown price is never guessed


def test_llm_error_is_logged(db):
    class Bad:
        name = "bad"
        def complete(self, **kw):
            raise TimeoutError("boom")
    with pytest.raises(RuntimeError):
        LLMClient(provider=Bad(), cost_tracker=CostTracker(pricing={})).complete(
            system="s", messages=[{"role": "user", "content": "q"}], component="t")
    with session_scope() as s:
        row = s.query(LLMCall).one()
        assert row.status == "error" and "boom" in row.error


def test_cost_basis_fits_its_database_column(tmp_path):
    """A priced call logs cost_basis; a full file path in it overflowed VARCHAR(64) on PostgreSQL."""
    f = tmp_path / ("deeply_nested_" * 6) / "llm_pricing.json"
    f.parent.mkdir(parents=True)
    f.write_text('{"m": {"input_per_mtok": 1.0, "output_per_mtok": 2.0}}')
    cost, basis = CostTracker(f).estimate("m", 1000, 500)
    assert cost == pytest.approx(0.002) and len(basis) <= 64 and basis.endswith("llm_pricing.json")
