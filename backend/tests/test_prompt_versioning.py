"""AI observability (rubric C6): prompt and model versions are logged, and a prompt edit cannot go unversioned."""
import hashlib

from app.database.connection import session_scope
from app.database.models import LLMCall
from app.schemas.persona import PersonaSpec
from app.services.llm.client import LLMClient
from app.services.llm.cost_tracker import CostTracker
from app.services.llm.providers.mock import MockProvider
from app.services.persona_agents.prompts import AGENT_PROMPT_VERSION, BASE_SYSTEM, persona_text

# If this fails you changed the agent prompt text: bump AGENT_PROMPT_VERSION in prompts.py, then update this hash.
PINNED = {"agent-prompt-v1": "57a56bc91339e853"}


def test_agent_prompt_text_is_pinned_to_its_version():
    p = PersonaSpec(role="r", literacy="low", digital_skill="low", narrative="n", constraints=["c"])
    assert hashlib.sha256((BASE_SYSTEM + persona_text(p)).encode()).hexdigest()[:16] == PINNED[AGENT_PROMPT_VERSION]


def test_every_call_logs_prompt_hash_and_version(db):
    client = LLMClient(provider=MockProvider(), cost_tracker=CostTracker(pricing={}))
    client.complete(system="system text", messages=[{"role": "user", "content": "q"}], component="t", prompt_version="demo-v7")
    client.complete(system="system text", messages=[{"role": "user", "content": "q"}], component="t")
    with session_scope() as s:
        rows = s.query(LLMCall).order_by(LLMCall.created_at).all()
        assert rows[0].prompt_hash == hashlib.sha256(b"system text").hexdigest()[:16]
        assert rows[0].prompt_version == "demo-v7" and rows[1].prompt_version is None and rows[1].prompt_hash == rows[0].prompt_hash
        assert rows[0].model and rows[0].latency_ms is not None and rows[0].status == "ok"
