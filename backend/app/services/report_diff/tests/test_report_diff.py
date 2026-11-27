import json
import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from report_diff import DiffEntry, RunDiff, diff_runs
from synthesis.models import Finding


def make_finding(
    finding_id="f1",
    run_id="r1",
    source="agent",
    category="usability",
    severity="medium",
    role="doctor",
    task_id="t1",
    page="/home",
    element="book-button",
    evidence="evidence",
    issue_type="dead-control",
    impact=None,
    frequency=None,
    role_blocking=False,
    fingerprint="",
    run_ids=None,
):
    return Finding(
        finding_id=finding_id,
        run_id=run_id,
        source=source,
        category=category,
        severity=severity,
        role=role,
        task_id=task_id,
        page=page,
        element=element,
        evidence=evidence,
        issue_type=issue_type,
        impact=impact,
        frequency=frequency,
        role_blocking=role_blocking,
        fingerprint=fingerprint,
        run_ids=list(run_ids) if run_ids is not None else [],
    )


def fingerprints(entries):
    return [entry.fingerprint for entry in entries]


def test_classifies_resolved_still_present_and_new():
    before = [
        make_finding(finding_id="a", fingerprint="fp-resolved"),
        make_finding(finding_id="b", fingerprint="fp-still"),
    ]
    after = [
        make_finding(finding_id="c", fingerprint="fp-still"),
        make_finding(finding_id="d", fingerprint="fp-new"),
    ]

    result = diff_runs(before, after)

    assert fingerprints(result.resolved) == ["fp-resolved"]
    assert fingerprints(result.still_present) == ["fp-still"]
    assert fingerprints(result.new) == ["fp-new"]
    assert result.counts == {
        "resolved": 1,
        "still_present": 1,
        "new": 1,
        "total": 3,
    }


def test_duplicate_fingerprints_collapse_and_keep_all_run_ids():
    before = [
        make_finding(finding_id="f2", run_id="run-b", fingerprint="dup"),
        make_finding(finding_id="f1", run_id="run-a", fingerprint="dup"),
    ]
    after = [
        make_finding(finding_id="f3", run_id="run-c", fingerprint="dup"),
        make_finding(
            finding_id="f0",
            run_id="run-z",
            fingerprint="dup",
            run_ids=["run-y"],
        ),
    ]

    result = diff_runs(before, after)

    assert result.resolved == []
    assert result.new == []
    assert len(result.still_present) == 1
    entry = result.still_present[0]
    assert entry.run_ids == ["run-a", "run-b", "run-c", "run-y", "run-z"]
    assert entry.finding.finding_id == "f0"


def test_fingerprint_fallback_when_missing():
    finding = make_finding(
        finding_id="no-fp",
        role=" Doctor ",
        task_id="Task 1",
        page="/Home Page",
        element="Book  Now!",
        issue_type="Dead Control",
        fingerprint="",
    )

    result = diff_runs([finding], [])

    assert len(result.resolved) == 1
    assert result.resolved[0].fingerprint == (
        "doctor|task-1|home-page|book-now|dead-control"
    )


def test_explicit_fingerprint_is_preserved():
    finding = make_finding(fingerprint="custom|fp", role="doctor", issue_type="x")
    result = diff_runs([finding], [])
    assert result.resolved[0].fingerprint == "custom|fp"


def test_empty_inputs():
    result = diff_runs([], [])

    assert result.resolved == []
    assert result.still_present == []
    assert result.new == []
    assert result.counts == {
        "resolved": 0,
        "still_present": 0,
        "new": 0,
        "total": 0,
    }
    assert isinstance(result, RunDiff)


def test_stable_ordering_and_order_independence():
    before = [
        make_finding(finding_id="f1", fingerprint="fp-z"),
        make_finding(finding_id="f2", fingerprint="fp-a"),
        make_finding(finding_id="f3", fingerprint="fp-m"),
    ]
    after = [
        make_finding(finding_id="f4", fingerprint="fp-z"),
        make_finding(finding_id="f5", fingerprint="fp-b"),
    ]

    forward = diff_runs(before, after)
    reversed_input = diff_runs(list(reversed(before)), list(reversed(after)))

    assert forward.as_dict() == reversed_input.as_dict()
    assert fingerprints(forward.resolved) == ["fp-a", "fp-m"]
    assert fingerprints(forward.new) == ["fp-b"]
    assert fingerprints(forward.still_present) == ["fp-z"]


def test_source_tags_are_preserved_and_not_merged():
    before = [
        make_finding(finding_id="agent-1", source="agent", fingerprint="shared"),
        make_finding(finding_id="axe-1", source="axe", fingerprint="shared"),
    ]
    after = [
        make_finding(
            finding_id="agent-2", source="agent", fingerprint="shared"
        ),
    ]

    result = diff_runs(before, after)

    assert len(result.still_present) == 1
    entry = result.still_present[0]
    assert entry.sources == ["agent", "axe"]
    assert set(entry.by_source) == {"agent", "axe"}
    assert entry.by_source["agent"].source == "agent"
    assert entry.by_source["axe"].source == "axe"
    assert entry.by_source["agent"].finding_id == "agent-1"
    assert entry.by_source["axe"].finding_id == "axe-1"
    assert all(finding.source in {"agent", "axe"} for finding in entry.by_source.values())


def test_accepts_duck_typed_objects():
    before = [
        SimpleNamespace(
            finding_id="x1",
            run_id="r1",
            run_ids=[],
            source="agent",
            role="nurse",
            task_id="t9",
            page="/p",
            element="e",
            issue_type="dead-control",
            fingerprint="",
        )
    ]

    result = diff_runs(before, [])

    assert len(result.resolved) == 1
    entry = result.resolved[0]
    assert entry.fingerprint == "nurse|t9|p|e|dead-control"
    assert entry.finding.finding_id == "x1"
    assert entry.sources == ["agent"]


def test_serialization_round_trip():
    before = [
        make_finding(
            finding_id="a",
            run_id="run-1",
            source="agent",
            fingerprint="fp-1",
            run_ids=["run-0"],
        ),
        make_finding(
            finding_id="b",
            run_id="run-1",
            source="axe",
            fingerprint="fp-1",
        ),
        make_finding(finding_id="c", run_id="run-2", fingerprint="fp-gone"),
    ]
    after = [
        make_finding(finding_id="d", run_id="run-3", fingerprint="fp-1"),
        make_finding(finding_id="e", run_id="run-3", fingerprint="fp-new"),
    ]

    result = diff_runs(before, after)
    payload = result.as_dict()

    assert json.loads(json.dumps(payload)) == payload

    restored = RunDiff.from_dict(json.loads(json.dumps(payload)))
    assert restored.as_dict() == payload

    entry_payload = result.still_present[0].as_dict()
    assert DiffEntry.from_dict(entry_payload).as_dict() == entry_payload

    # ``to_dict`` is the documented alias for ``as_dict``.
    assert result.to_dict() == payload
    assert result.still_present[0].to_dict() == entry_payload


def test_serialized_finding_matches_frozen_contract_fields():
    finding = make_finding(finding_id="f1", fingerprint="fp")
    result = diff_runs([finding], [])
    data = result.resolved[0].as_dict()["finding"]
    assert set(data) == {
        "finding_id",
        "run_id",
        "source",
        "category",
        "severity",
        "role",
        "task_id",
        "page",
        "element",
        "evidence",
        "fingerprint",
        "issue_type",
        "impact",
        "frequency",
        "role_blocking",
        "run_ids",
    }
