"""A5: URL / text / DB outcome checks + judge adapter, on the SYNTHETIC fixture."""
import sqlite3

import pytest

from app.schemas.task import ExpectedOutcome, Task
from app.services.browser.playwright_manager import PlaywrightManager
from app.services.dashboards.fixture_loader import load_fixture
from app.services.outcome_checker.checker import OutcomeChecker
from app.services.outcome_checker.database_checker import UnsafeQueryError, check_database, validate_readonly_sql
from app.services.outcome_checker.judge_adapter import HasanJudgeAdapter, JudgeRequest, JudgeResult, MockJudge, check_with_judge
from app.services.outcome_checker.url_checker import check_url
from app.services.reset.reset_manager import ResetManager


def mk(otype, value):
    return Task(task_id="t", dashboard="synthetic_clinic", role="patient", description="d",
                expected_outcome=ExpectedOutcome(type=otype, value=value))


# ---------------------------------------------------------------- pure URL logic
@pytest.mark.parametrize("actual,exp,ok", [
    ("http://h/consent", "http://h/consent", True),
    ("http://h/consent/", "http://h/consent", True),
    ("http://h/consent?x=1", "http://h/consent", False),                       # exact includes query
    ("http://h/consent?x=1", {"url": "http://h/consent", "match": "ignore_query"}, True),
    ("http://other:99/consent?x=1", "/consent", True),                         # relative => path match
    ("http://h/appointments", "/consent", False),
    ("http://h/a/b/c", {"url": "/a", "match": "prefix"}, True),
    ("http://h/item/42", {"url": r"/item/\d+$", "match": "regex"}, True),
    ("http://h/item/x", {"url": r"/item/\d+$", "match": "regex"}, False),
])
def test_url_modes(actual, exp, ok):
    r = check_url(actual, exp)
    assert r.success is ok and r.evidence["final_url"] == actual and not r.judge_based and r.outcome_type == "url"


# ---------------------------------------------------------------- DB safety (no browser)
def test_sql_validation_blocks_destructive_and_multi_statement():
    assert validate_readonly_sql("SELECT 1;") == "SELECT 1"
    for bad in ["DELETE FROM notes", "SELECT 1; DROP TABLE notes", "UPDATE notes SET text='x'",
                "SELECT * FROM notes -- hi", "PRAGMA writable_schema=1", "INSERT INTO notes VALUES (1)"]:
        with pytest.raises(UnsafeQueryError):
            validate_readonly_sql(bad)


def test_unknown_query_id_fails_closed():
    from sqlalchemy import create_engine
    r = check_database(create_engine("sqlite://"), {}, {"query_id": "x", "params": {}})
    assert not r.success and "not registered" in r.reason


def test_registered_destructive_query_is_refused_at_execution():
    from sqlalchemy import create_engine
    with pytest.raises(UnsafeQueryError):
        check_database(create_engine("sqlite://"), {"bad": "DELETE FROM t"}, {"query_id": "bad"})


def test_query_params_are_bound_not_interpolated(tmp_path):
    from sqlalchemy import create_engine
    p = tmp_path / "x.db"
    con = sqlite3.connect(p); con.execute("CREATE TABLE t(a TEXT)"); con.execute("INSERT INTO t VALUES ('ok')"); con.commit(); con.close()
    eng = create_engine(f"sqlite:///{p.as_posix()}")
    reg = {"q": "SELECT a FROM t WHERE a = :v"}
    assert check_database(eng, reg, {"query_id": "q", "params": {"v": "ok"}}).success
    assert not check_database(eng, reg, {"query_id": "q", "params": {"v": "ok' OR '1'='1"}}).success


# ---------------------------------------------------------------- judge adapter (mock)
def test_judge_adapter_marks_result_judge_based():
    from app.services.outcome_checker.judge_adapter import JudgeRequest, check_with_judge
    req = JudgeRequest(task={"description": "d", "expected_outcome": {"type": "judge", "value": "Saved"}},
                       trace=[], final_page_text="Record Saved ok", final_url="http://h/")
    r = check_with_judge(MockJudge(), req, "Saved")
    assert r.judge_based and r.outcome_type == "judge" and r.verification_method.startswith("llm_judge")
    assert r.evidence["judge_reason"]


def test_hasan_adapter_wraps_judge_task_through_llm_client(db):
    from types import SimpleNamespace
    from app.database.connection import session_scope
    from app.database.models import LLMCall
    from app.services.llm.client import LLMClient
    from app.services.llm.providers.mock import MockProvider
    seen = {}

    def fake_judge_task(task, trace, shots, model):          # same signature as Hasan's backend/genai/judge.judge_task
        seen["reply"] = model("prompt", [])
        return SimpleNamespace(success=True, reason="looks complete here", evidence_step=3)
    adapter = HasanJudgeAdapter(fake_judge_task, LLMClient(provider=MockProvider()), run_id="r9")
    res = adapter.judge(type("R", (), {"task": {}, "trace": [], "final_screenshots": []})())
    assert res == JudgeResult(True, "looks complete here", 3)
    with session_scope() as s:
        assert s.query(LLMCall).filter_by(component="outcome_judge", run_id="r9").count() == 1


# ---------------------------------------------------------------- live fixture
pytestmark_browser = pytest.mark.browser


@pytest.fixture()
def live(tmp_path, db):
    pw = PlaywrightManager().start()
    adapter = load_fixture(tmp_path / "c")
    rm = ResetManager(pw)
    yield adapter, rm
    rm.close(); pw.close(); adapter.stop()


@pytest.mark.browser
def test_url_checker_success_failure_and_alternative_paths(live):
    adapter, rm = live
    chk = OutcomeChecker()
    t = mk("url", {"url": "/consent", "match": "path"})
    r = rm.reset(adapter)
    assert not chk.check(t, r.page).success                                 # not done yet
    r.page.click("text=Informed consent")                                   # path 1: sidebar link
    assert chk.check(t, r.page).success
    r = rm.reset(adapter)
    r.page.goto(adapter.base_url + "/consent")                              # path 2: typed URL
    assert chk.check(t, r.page).success


@pytest.mark.browser
def test_text_checker(live):
    adapter, rm = live
    chk = OutcomeChecker()
    t = mk("text", "Profile updated")
    r = rm.reset(adapter)
    r.page.goto(adapter.base_url + "/profile")
    assert not chk.check(t, r.page).success
    r.page.fill("#phone", "5550100"); r.page.click("text=Save profile")
    res = chk.check(t, r.page)
    assert res.success and res.evidence["matched_text"] == "Profile updated" and res.evidence["page_url"].endswith("/profile?msg=Profile+updated")


@pytest.mark.browser
def test_db_checker_success_failure_with_two_valid_paths(live):
    adapter, rm = live
    chk = OutcomeChecker()
    t = mk("db", {"query_id": "appointment_exists", "params": {"date": "2026-03-12", "doctor": "Dr. Rahman"}})
    r = rm.reset(adapter)
    assert not chk.check(t, r.page, adapter=adapter).success
    r.page.goto(adapter.base_url + "/appointments/new")                     # path 1: direct URL
    r.page.fill("#date", "2026-03-12"); r.page.select_option("#doctor", "Dr. Rahman"); r.page.click("text=Confirm booking")
    res = chk.check(t, r.page, adapter=adapter)
    assert res.success and res.evidence["matched_row"]["doctor"] == "Dr. Rahman" and res.verification_method == "db_query:appointment_exists"
    r = rm.reset(adapter)
    r.page.click("text=Appointments"); r.page.click("text=Book appointment")  # path 2: via navigation
    r.page.fill("#date", "2026-03-12"); r.page.select_option("#doctor", "Dr. Rahman"); r.page.click("text=Confirm booking")
    assert chk.check(t, r.page, adapter=adapter).success


@pytest.mark.browser
def test_db_wrong_values_fail(live):
    adapter, rm = live
    r = rm.reset(adapter)
    r.page.goto(adapter.base_url + "/appointments/new")
    r.page.fill("#date", "2026-03-13"); r.page.click("text=Confirm booking")   # wrong date, default doctor
    t = mk("db", {"query_id": "appointment_exists", "params": {"date": "2026-03-12", "doctor": "Dr. Rahman"}})
    assert not OutcomeChecker().check(t, r.page, adapter=adapter).success


@pytest.mark.browser
def test_judge_outcome_path_marked_judge_based(live):
    adapter, rm = live
    r = rm.reset(adapter)
    t = mk("judge", {"criteria": "Welcome to the clinic portal"})
    res = OutcomeChecker(judge=MockJudge()).check(t, r.page)
    assert res.success and res.judge_based
    assert not OutcomeChecker().check(t, r.page).success                      # no judge configured => fails closed


def test_real_llm_judge_end_to_end_through_shared_client(db):
    import json
    from app.services.llm.client import LLMClient
    from app.services.llm.providers.mock import MockProvider
    from app.services.outcome_checker.llm_judge import judge_task
    verdict = {"success": True, "reason": "The confirmation text is on the final page.", "evidence_step": 1}
    llm = LLMClient(provider=MockProvider(handler=lambda system, messages: json.dumps(verdict)))
    req = JudgeRequest(task={"description": "Book a visit", "expected_outcome": {"type": "judge", "value": {"criteria": "booked"}}},
                       trace=[{"step": 1, "action": "finish", "target_id": None, "reasoning": "done"}])
    r = check_with_judge(HasanJudgeAdapter(judge_task, llm, run_id="r10"), req, "booked")
    assert r.success and r.verification_method == "llm_judge:hasan_llm_judge"


def test_default_judge_is_off_on_mock_and_bad_replies_fail_closed(db):
    from app.services.llm.client import LLMClient
    from app.services.llm.providers.mock import MockProvider
    from app.services.outcome_checker.judge_adapter import default_judge
    from app.services.outcome_checker.llm_judge import judge_task
    assert default_judge(LLMClient(provider=MockProvider())) is None
    real = MockProvider()
    real.name = "anthropic"
    assert isinstance(default_judge(LLMClient(provider=real)), HasanJudgeAdapter)
    # the mock's default reply is not a verdict, so the judge gives up and the outcome fails instead of crashing
    r = check_with_judge(HasanJudgeAdapter(judge_task, LLMClient(provider=MockProvider())),
                         JudgeRequest(task={"description": "x", "expected_outcome": {}}, trace=[]), "x")
    assert not r.success and r.judge_based
