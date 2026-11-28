"""A4: every Persona Engine filter, the pipeline, leakage, sensitivity and freeze."""
import json

import pytest

from app.schemas.observation import RawElement, RawPage, RawTextBlock
from app.services.persona_engine.config import default_config, sensitivity_config
from app.services.persona_engine.engine import PersonaEngine
from app.services.persona_engine.filters.controls import apply_control_filter, apply_control_filter_blocks
from app.services.persona_engine.filters.errors import filter_error_text
from app.services.persona_engine.filters.patience import PatienceTracker
from app.services.persona_engine.filters.reading_budget import apply_reading_budget, truncate_words
from app.services.persona_engine.filters.vocabulary import Vocabulary, apply_vocabulary
from app.services.persona_engine import freeze as fz

CFG = default_config()
LONG = " ".join(f"word{i}" for i in range(100))


# ------------------------------------------------------------------ reading budget
def blocks():
    return [RawTextBlock(kind="heading", text="A very long heading " + LONG),
            RawTextBlock(kind="label", text=LONG),
            RawTextBlock(kind="paragraph", text=LONG),
            RawTextBlock(kind="status", text=LONG)]


@pytest.mark.parametrize("level,n", [("low", 15), ("medium", 40)])
def test_reading_truncates_paragraph(level, n):
    out, log = apply_reading_budget(blocks(), level, CFG)
    assert len(out[2].text.rstrip("…").split()) == n and out[2].text.endswith("…")
    assert log and log[0].kind == "paragraph" and log[0].original_words == 100


def test_reading_high_keeps_full_text():
    out, log = apply_reading_budget(blocks(), "high", CFG)
    assert out[2].text == LONG and not log


def test_reading_preserves_headings_labels_status():
    out, _ = apply_reading_budget(blocks(), "low", CFG)
    assert out[0].text == blocks()[0].text and out[1].text == LONG and out[3].text == LONG


def test_reading_limit_configurable():
    c = CFG.model_copy(deep=True)
    c.reading_budget_words["low"] = 5
    out, _ = apply_reading_budget(blocks(), "low", c)
    assert len(out[2].text.rstrip("…").split()) == 5
    assert truncate_words("a b c", 5) == ("a b c", False)


def test_reading_debug_log_has_counts_not_text():
    _, log = apply_reading_budget(blocks(), "low", CFG)
    assert "word99" not in json.dumps([l.__dict__ for l in log])


# ------------------------------------------------------------------ vocabulary
def test_vocab_common_words_visible_jargon_masked_low():
    v = Vocabulary("low", CFG)
    t, n = apply_vocabulary("Please take your medicine with water before hypertension checks", v)
    assert "medicine" in t and "water" in t
    assert "hypertension" not in t and "[unfamiliar word]" in t and n >= 1


def test_vocab_high_unrestricted():
    t, n = apply_vocabulary("anticoagulant hypertension titration", Vocabulary("high", CFG))
    assert n == 0 and t == "anticoagulant hypertension titration"


def test_vocab_lay_terms_familiar_to_medium_not_low():
    assert Vocabulary("medium", CFG).is_familiar("consent")
    assert not Vocabulary("low", CFG).is_familiar("consent")


def test_vocab_protects_numbers_short_words_and_placeholders():
    t, _ = apply_vocabulary("[icon] 12 March at 10:30", Vocabulary("low", CFG))
    assert t == "[icon] 12 March at 10:30"


def test_vocab_thresholds_configurable():
    c = CFG.model_copy(deep=True)
    c.vocab_top_n["low"] = 200
    assert not Vocabulary("low", c).is_familiar("appointment")
    c.vocab_top_n["low"] = 50000
    assert Vocabulary("low", c).is_familiar("appointment")


def test_vocab_domain_list_loaded_from_file(tmp_path):
    f = tmp_path / "jargon.txt"
    f.write_text("# comment\nzorblax\n")
    c = CFG.model_copy(update={"domain_jargon_file": str(f)}, deep=True)
    v = Vocabulary("low", c)
    assert "zorblax" in v.jargon and not v.is_familiar("zorblax")


def test_vocab_filter_has_no_planted_label_inputs():
    import inspect
    from app.services.persona_engine.filters import vocabulary
    src = inspect.getsource(vocabulary).lower()
    assert "planted" not in src.replace("planted issues", "").replace("planted-issue", "")  # only the docstring disclaimer


# ------------------------------------------------------------------ controls
def raw_page():
    els = [RawElement(id="e1", role="button", element_type="button", text="", aria_label="SECRET_ARIA",
                      title="SECRET_TITLE", tooltip="SECRET_TITLE", icon_only=True),
           RawElement(id="e2", role="link", element_type="a", text="Hidden menu link", hover_only=True),
           RawElement(id="e3", role="button", element_type="button", text="Help", tooltip="SECRET_TIP"),
           RawElement(id="e4", role="button", element_type="button", text="Save")]
    tb = [RawTextBlock(kind="tooltip", text="SECRET_POPUP"),
          RawTextBlock(kind="paragraph", text="menu text", hover_only=True),
          RawTextBlock(kind="paragraph", text="normal text")]
    return RawPage(url="http://x/", elements=els, text_blocks=tb)


def test_low_masks_icon_and_hides_hover_menu():
    els, dbg = apply_control_filter(raw_page(), "low", CFG, set())
    ids = {e.id: e for e in els}
    assert ids["e1"].visible_text == "[icon]" and ids["e1"].masked
    assert "e2" not in ids and dbg.removed_hover_only == ["e2"]
    assert "tooltip" not in ids["e3"].properties


def test_low_drops_tooltip_and_hover_text_blocks():
    out = apply_control_filter_blocks(raw_page().text_blocks, "low", CFG)
    assert [b.text for b in out] == ["normal text"]


def test_medium_reveals_tooltip_only_after_hover():
    before, _ = apply_control_filter(raw_page(), "medium", CFG, set())
    after, _ = apply_control_filter(raw_page(), "medium", CFG, {"e1"})
    b = {e.id: e for e in before}
    a = {e.id: e for e in after}
    assert b["e1"].visible_text == "[icon]" and "tooltip" not in b["e3"].properties
    assert a["e1"].visible_text == "SECRET_TITLE" and not a["e1"].masked


def test_medium_hover_tooltip_for_normal_element():
    after, _ = apply_control_filter(raw_page(), "medium", CFG, {"e3"})
    assert {e.id: e for e in after}["e3"].properties["tooltip"] == "SECRET_TIP"


def test_high_gets_normal_observation():
    els, _ = apply_control_filter(raw_page(), "high", CFG, set())
    d = {e.id: e for e in els}
    assert d["e1"].visible_text == "SECRET_ARIA" and "e2" in d and d["e3"].properties["tooltip"] == "SECRET_TIP"


# ------------------------------------------------------------------ errors
ERR = "Could not save. ERR_CONNECTION_RESET (HTTP 502) Please check your connection.\n  at app.save (svc.js:88:12)"


def test_error_low_masks_codes_keeps_plain():
    t = filter_error_text(ERR, "low", CFG)
    assert "ERR_CONNECTION_RESET" not in t and "502" not in t and "svc.js" not in t
    assert "[error text]" in t and "Could not save" in t and "check your connection" in t


def test_error_low_pure_technical_becomes_token():
    assert filter_error_text("NullPointerException at com.x.Y(Y.java:12)", "low", CFG) == "[error text]"


def test_error_medium_plain_only():
    t = filter_error_text(ERR, "medium", CFG)
    assert "ERR_" not in t and "502" not in t and "[error text]" not in t
    assert "Could not save" in t and "check your connection" in t


def test_error_high_full():
    assert filter_error_text(ERR, "high", CFG) == ERR


# ------------------------------------------------------------------ patience
def test_patience_counts_steps_and_backtracks():
    p = PatienceTracker("low", CFG)
    p.observe_url("/a"); p.record_action("click", "e1", True)
    p.observe_url("/b"); p.record_action("click", "e2", True)
    p.observe_url("/a")                       # returned to earlier page -> backtrack
    p.record_action("back", None, True)       # explicit back
    assert p.state.steps == 3 and p.state.backtracks == 2


def test_patience_repeated_failures_count_as_backtracks():
    p = PatienceTracker("high", CFG)
    p.record_action("click", "e1", False)
    assert p.state.backtracks == 0
    p.record_action("click", "e1", False)
    assert p.state.backtracks == 1 and p.state.repeated_failures == 1


def test_patience_budget_exhausts_by_steps_and_backtracks():
    p = PatienceTracker("low", CFG)
    for i in range(15):
        assert not p.exhausted
        p.record_action("click", f"e{i}", True)
    assert p.exhausted
    q = PatienceTracker("low", CFG)
    q.record_action("back", None, True); q.record_action("back", None, True)
    assert q.exhausted


def test_patience_never_exceeds_global_budget():
    c = CFG.model_copy(deep=True)
    c.patience_steps["high"] = 99
    assert PatienceTracker("high", c).max_steps == 35


def forced_page():
    return RawPage(url="http://x/p", elements=[RawElement(id="e1", role="button", element_type="button", text="Go")],
                   text_blocks=[RawTextBlock(kind="paragraph", text="hello")])


def test_engine_forces_give_up_and_agent_cannot_override():
    eng = PersonaEngine(CFG, "low", "low")
    for _ in range(15):
        eng.record_action("click", "e1", True)
    out = eng.process(forced_page(), step=16, global_budget=35)
    assert out.forced_action is not None
    assert out.forced_action.name == "give_up" and out.forced_action.reason == "too confusing"
    assert out.observation.budget_left == 0
    # the forced action is a property of the engine output, decided before any model call
    assert PersonaEngine(CFG, "low", "low").process(forced_page(), 1, 35).forced_action is None


def test_engine_hover_gating():
    assert not PersonaEngine(CFG, "low", "low").hover_allowed()
    assert PersonaEngine(CFG, "high", "high").hover_allowed()


# ------------------------------------------------------------------ pipeline + leakage
def full_demo_page():
    return RawPage(url="http://x/", elements=raw_page().elements, text_blocks=raw_page().text_blocks + [
        RawTextBlock(kind="error", text="Failed: ERR_CONNECTION_RESET"),
        RawTextBlock(kind="paragraph", text=LONG)])


def test_low_and_high_observations_differ():
    low = PersonaEngine(CFG, "low", "low").process(full_demo_page(), 1, 35).observation
    high = PersonaEngine(CFG, "high", "high").process(full_demo_page(), 1, 35).observation
    assert low.model_dump() != high.model_dump()
    assert len(low.elements) < len(high.elements)


def test_final_observation_does_not_leak_filtered_information():
    low = PersonaEngine(CFG, "low", "low").process(full_demo_page(), 1, 35).observation
    blob = json.dumps(low.model_dump())
    for secret in ("SECRET_ARIA", "SECRET_TITLE", "SECRET_TIP", "SECRET_POPUP", "Hidden menu link", "menu text",
                   "ERR_CONNECTION_RESET", "word99"):
        assert secret not in blob, secret


def test_pipeline_is_deterministic():
    a = PersonaEngine(CFG, "low", "low").process(full_demo_page(), 1, 35).observation
    b = PersonaEngine(CFG, "low", "low").process(full_demo_page(), 1, 35).observation
    assert a == b


def test_pipeline_order_validation():
    c = CFG.model_copy(update={"pipeline_order": ["vocabulary", "controls"]})
    with pytest.raises(ValueError):
        PersonaEngine(c, "low", "low")


def test_high_matches_unconstrained_text():
    page = full_demo_page()
    high = PersonaEngine(CFG, "high", "high").process(page, 1, 35).observation
    assert high.text_blocks == [b.text for b in page.text_blocks]


# ------------------------------------------------------------------ sensitivity + freeze
def test_sensitivity_config_one_step_each_way():
    lo, hi = sensitivity_config(CFG, "lower"), sensitivity_config(CFG, "higher")
    assert lo.reading_budget_words["low"] < 15 < hi.reading_budget_words["low"]
    assert lo.reading_budget_words["high"] is None
    assert lo.patience_backtracks["low"] < CFG.patience_backtracks["low"] < hi.patience_backtracks["low"]
    assert lo.error_mode["medium"] == "mask_codes" and hi.error_mode["medium"] == "full"
    assert lo.version.endswith("sens-lower") and CFG.reading_budget_words["low"] == 15   # primary untouched
    assert hi.patience_steps["high"] <= 35


def test_freeze_records_version_commit_timestamp_and_is_immutable(tmp_path, db):
    rec = fz.freeze_config(CFG, config_dir=tmp_path, commit="abc123")
    assert rec["git_commit"] == "abc123" and rec["frozen_at"] and rec["version"] == CFG.version
    loaded = fz.load_config(CFG.version, config_dir=tmp_path, require_frozen=True)
    assert loaded == CFG
    with pytest.raises(fz.ConfigAlreadyFrozen):
        fz.freeze_config(CFG, config_dir=tmp_path)
    v2 = fz.new_version_from(CFG, "primary-v2", repeat_fail_threshold=3)
    fz.freeze_config(v2, config_dir=tmp_path, commit="def456")
    assert fz.load_config("primary-v1", config_dir=tmp_path).repeat_fail_threshold == 2   # history intact


def test_tampered_frozen_config_detected(tmp_path, db):
    fz.freeze_config(CFG, config_dir=tmp_path, commit="x")
    p = fz.frozen_path(CFG.version, tmp_path)
    rec = json.loads(p.read_text())
    rec["config"]["reading_budget_words"]["low"] = 99
    p.write_text(json.dumps(rec))
    with pytest.raises(fz.ConfigTampered):
        fz.load_config(CFG.version, config_dir=tmp_path)


def test_require_frozen_rejects_unfrozen(tmp_path):
    with pytest.raises(fz.ConfigNotFrozen):
        fz.load_config(CFG.version, config_dir=tmp_path, require_frozen=True)


# ------------------------------------------------------------------ live browser
@pytest.mark.browser
def test_live_demo_page_low_vs_high_differ_and_dom_untouched():
    from app.services.persona_engine.demo import DEMO_HTML, preview_html
    r = preview_html(DEMO_HTML, ["low", "medium", "high"])
    low, med, high = (r[k]["observation"] for k in ("low", "medium", "high"))
    assert low != high
    texts = {k: [e["visible_text"] for e in r[k]["observation"]["elements"]] for k in r}
    assert "[icon]" in texts["low"] and "Open settings panel" in texts["high"]
    assert "View lab results" not in texts["low"] and "View lab results" not in texts["high"]  # hover-only: needs a real hover
    blob = json.dumps(low)
    assert "Open settings panel" not in blob and "ERR_CONNECTION_RESET" not in blob and "anticoagulant" not in blob
    assert "ERR_CONNECTION_RESET" in json.dumps(high)


@pytest.mark.browser
def test_live_real_dom_is_not_modified_by_engine():
    from playwright.sync_api import sync_playwright
    from app.services.persona_engine.demo import DEMO_HTML
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page()
        pg.set_content(DEMO_HTML)
        before = pg.content()
        PersonaEngine(CFG, "low", "low").observe(pg, 1, 35)
        assert pg.content() == before
        assert pg.query_selector("#gear[aria-label]")      # controls still exist for the real browser
        b.close()


@pytest.mark.browser
def test_live_hover_reveals_menu_for_high_but_never_low():
    from playwright.sync_api import sync_playwright
    from app.services.persona_engine.demo import DEMO_HTML
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page()
        pg.set_content(DEMO_HTML)
        pg.hover(".menu")                                  # physically hover the trigger
        high = PersonaEngine(CFG, "high", "high").observe(pg, 1, 35).observation
        low = PersonaEngine(CFG, "low", "low").observe(pg, 1, 35).observation
        assert "View lab results" in [e.visible_text for e in high.elements]
        assert all("lab results" not in e.visible_text for e in low.elements)
        b.close()
