"""The secret scanner (rubric C3) must actually detect keys, and must allow documented placeholders."""
import importlib.util
from pathlib import Path

SPEC = importlib.util.spec_from_file_location("scan_secrets", Path(__file__).resolve().parents[2] / "scripts" / "scan_secrets.py")
scan = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(scan)


def found(line):
    return [name for name, _ in scan.hits(line)]


def test_detects_provider_keys_and_database_passwords():
    fake = "A1b2C3d4" * 5                                    # built at runtime: no key-like text is stored in the repo
    assert found("KEY=" + "gsk_" + fake) == ["groq_key"]
    assert found("KEY=" + "sk-or-v1-" + fake) == ["openrouter_key"]
    assert found("KEY=" + "sk-ant-" + fake) == ["anthropic_key"]
    assert found("-----BEGIN " + "PRIVATE KEY-----") == ["private_key_block"]
    assert found("DATABASE_URL=postgresql+psycopg://admin:S3cretPass99@db.example.org:5432/app") == ["db_url_with_password"]


def test_allows_documented_placeholders():
    for line in ["DATABASE_URL=postgresql+psycopg://rolelens:CHANGE_ME@localhost:5432/rolelens",
                 "DATABASE_URL=postgresql+psycopg://USER:PASSWORD@host:5432/postgres",
                 "postgresql://postgres.<ref>:[YOUR-PASSWORD]@aws-0.pooler.supabase.com:5432/postgres",
                 "postgresql+psycopg://rolelens:${POSTGRES_PASSWORD:-rolelens_dev_password}@db:5432/rolelens",
                 "OPENAI_API_KEY=", "# set gsk_ keys in .env"]:
        assert found(line) == [], line


def test_masks_matches():
    assert "A1b2C3d4A1b2C3d4" not in scan.mask("gsk_" + "A1b2C3d4" * 5)
