import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from synthesis.models import Finding
from synthesis.fingerprint import make_fingerprint, apply_fingerprints
from synthesis.dedup import dedup
from synthesis.severity import compute_severity, severity_rank
from synthesis.grouping import group_by_category, rank
from synthesis.pipeline import synthesize


def make_finding(
    finding_id="f1",
    run_id="r1",
    source="agent",
    category="usability",
    severity="",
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


def test_fingerprint_normalizes_and_is_stable():
    first = make_fingerprint(
        " Doctor ", " Task 1 ", "/Home Page", "Book  Now!", "Dead Control"
    )
    second = make_fingerprint(
        "doctor", "task 1", "home-page", "book-now", "dead-control"
    )
    assert first == second == "doctor|task-1|home-page|book-now|dead-control"


def test_fingerprint_excludes_source_and_run_id():
    agent = make_finding(source="agent", run_id="run-a")
    detector = make_finding(source="axe", run_id="run-b")
    apply_fingerprints([agent, detector])
    assert agent.fingerprint == detector.fingerprint


def test_apply_fingerprints_fills_missing_and_preserves_existing():
    missing = make_finding(fingerprint="")
    explicit = make_finding(finding_id="f2", fingerprint="custom|fp")
    apply_fingerprints([missing, explicit])
    assert missing.fingerprint == make_fingerprint(
        missing.role,
        missing.task_id,
        missing.page,
        missing.element,
        missing.issue_type,
    )
    assert explicit.fingerprint == "custom|fp"


def test_dedup_merges_same_source_across_runs():
    first = make_finding(
        finding_id="f1",
        run_id="run-a",
        severity="medium",
        impact=2,
        frequency=1,
        fingerprint="fp|one",
        run_ids=["run-0"],
    )
    second = make_finding(
        finding_id="f2",
        run_id="run-b",
        severity="medium",
        impact=2,
        frequency=1,
        fingerprint="fp|one",
    )
    result = dedup([first, second])
    assert len(result) == 1
    assert result[0].source == "agent"
    assert result[0].fingerprint == "fp|one"
    assert result[0].run_ids == ["run-0", "run-a", "run-b"]


def test_dedup_keeps_highest_severity_representative():
    low = make_finding(
        finding_id="f1", run_id="r1", severity="low", impact=1, fingerprint="fp"
    )
    high = make_finding(
        finding_id="f2", run_id="r2", severity="high", impact=3, fingerprint="fp"
    )
    result = dedup([low, high])
    assert len(result) == 1
    assert result[0].severity == "high"
    assert result[0].impact == 3
    assert result[0].run_ids == ["r1", "r2"]


def test_dedup_does_not_merge_agent_and_detector():
    agent = make_finding(source="agent", severity="high", fingerprint="same")
    axe = make_finding(
        finding_id="f2", source="axe", severity="high", fingerprint="same"
    )
    result = dedup([agent, axe])
    assert len(result) == 2
    assert {finding.source for finding in result} == {"agent", "axe"}
    assert {finding.fingerprint for finding in result} == {"same"}


def test_dedup_is_order_independent():
    findings = [
        make_finding(finding_id="b", run_id="r2", severity="low", fingerprint="fp"),
        make_finding(finding_id="a", run_id="r1", severity="high", fingerprint="fp"),
        make_finding(finding_id="c", run_id="r3", source="axe", fingerprint="fp"),
    ]
    assert dedup(findings) == dedup(list(reversed(findings)))


def test_severity_formula_boundaries():
    assert compute_severity(1, 1, False) == "low"
    assert compute_severity(1, 2, False) == "low"
    assert compute_severity(1, 3, False) == "medium"
    assert compute_severity(2, 3, False) == "medium"
    assert compute_severity(3, 1, False) == "medium"
    assert compute_severity(3, 2, False) == "high"
    assert compute_severity(3, 3, False) == "high"
    assert compute_severity(3, 3, True) == "critical"
    assert compute_severity(1, 1, True) == "medium"
    assert compute_severity(2, 2, True) == "high"


def test_severity_is_monotonic():
    for frequency in (1, 2, 3):
        for role_blocking in (False, True):
            ranks = [
                severity_rank(compute_severity(impact, frequency, role_blocking))
                for impact in (1, 2, 3)
            ]
            assert ranks == sorted(ranks)
    for impact in (1, 2, 3):
        for role_blocking in (False, True):
            ranks = [
                severity_rank(compute_severity(impact, frequency, role_blocking))
                for frequency in (1, 2, 3)
            ]
            assert ranks == sorted(ranks)
    for impact in (1, 2, 3):
        for frequency in (1, 2, 3):
            assert severity_rank(compute_severity(impact, frequency, True)) >= (
                severity_rank(compute_severity(impact, frequency, False))
            )


def test_severity_rejects_out_of_range():
    for bad in (0, 4, -1):
        with pytest.raises(ValueError):
            compute_severity(bad, 1, False)
        with pytest.raises(ValueError):
            compute_severity(1, bad, False)


def test_apply_severity_fills_only_when_inputs_present():
    from synthesis.severity import apply_severity

    filled = make_finding(impact=3, frequency=3, role_blocking=True)
    apply_severity(filled)
    assert filled.severity == "critical"

    untouched = make_finding(severity="low")
    apply_severity(untouched)
    assert untouched.severity == "low"


def test_grouping_always_has_three_keys_and_sorts():
    findings = [
        make_finding(
            finding_id="a", category="usability", severity="low", fingerprint="fp-a"
        ),
        make_finding(
            finding_id="b",
            category="usability",
            severity="critical",
            fingerprint="fp-b",
        ),
        make_finding(
            finding_id="c",
            category="accessibility",
            severity="high",
            fingerprint="fp-c",
        ),
        make_finding(
            finding_id="d",
            category="functional",
            severity="medium",
            fingerprint="fp-d",
        ),
    ]
    groups = group_by_category(findings)
    assert set(groups) == {"usability", "accessibility", "functional"}
    assert [finding.finding_id for finding in groups["usability"]] == ["b", "a"]
    assert [finding.finding_id for finding in groups["accessibility"]] == ["c"]
    assert [finding.finding_id for finding in groups["functional"]] == ["d"]

    empty = group_by_category([])
    assert empty == {"usability": [], "accessibility": [], "functional": []}


def test_rank_sorts_by_severity_then_fingerprint():
    findings = [
        make_finding(
            finding_id="low-z", severity="low", fingerprint="fp-z"
        ),
        make_finding(
            finding_id="crit-b", severity="critical", fingerprint="fp-b"
        ),
        make_finding(
            finding_id="crit-a", severity="critical", fingerprint="fp-a"
        ),
    ]
    ranked = rank(findings)
    assert [finding.finding_id for finding in ranked] == ["crit-a", "crit-b", "low-z"]


def test_pipeline_counts_and_source_separation():
    findings = [
        make_finding(
            finding_id="agent-1",
            run_id="r1",
            source="agent",
            category="usability",
            impact=3,
            frequency=2,
            issue_type="dead-control",
            fingerprint="shared",
        ),
        make_finding(
            finding_id="agent-2",
            run_id="r2",
            source="agent",
            category="usability",
            impact=3,
            frequency=2,
            issue_type="dead-control",
            fingerprint="shared",
        ),
        make_finding(
            finding_id="axe-1",
            run_id="r1",
            source="axe",
            category="accessibility",
            impact=3,
            frequency=3,
            issue_type="dead-control",
            fingerprint="shared",
        ),
        make_finding(
            finding_id="ux-1",
            run_id="r1",
            source="ux_agent",
            category="usability",
            impact=2,
            frequency=2,
            issue_type="jargon",
            fingerprint="ux-fp",
        ),
        make_finding(
            finding_id="det-1",
            run_id="r1",
            source="detector",
            category="functional",
            impact=1,
            frequency=1,
            issue_type="broken-flow",
            fingerprint="det-fp",
        ),
    ]

    result = synthesize(findings)

    assert len(result.findings) == 4
    assert result.counts["total"] == 4
    assert result.source_breakdown == {
        "agent": 1,
        "ux_agent": 1,
        "axe": 1,
        "detector": 1,
    }
    assert result.counts["by_source"] == result.source_breakdown
    assert result.agent_found_count == 1
    assert result.detector_found_count == 2
    assert result.counts["by_category"] == {
        "usability": 2,
        "accessibility": 1,
        "functional": 1,
    }
    assert result.counts["by_severity"] == {
        "low": 1,
        "medium": 1,
        "high": 2,
        "critical": 0,
    }

    agent_finding = next(
        finding for finding in result.findings if finding.source == "agent"
    )
    assert agent_finding.run_ids == ["r1", "r2"]
    assert agent_finding.severity == "high"


def test_pipeline_empty_input():
    result = synthesize([])
    assert result.findings == []
    assert result.groups == {"usability": [], "accessibility": [], "functional": []}
    assert result.counts["total"] == 0
    assert result.counts["by_category"] == {
        "usability": 0,
        "accessibility": 0,
        "functional": 0,
    }
    assert result.counts["by_severity"] == {
        "low": 0,
        "medium": 0,
        "high": 0,
        "critical": 0,
    }
    assert result.source_breakdown == {
        "agent": 0,
        "ux_agent": 0,
        "axe": 0,
        "detector": 0,
    }
    assert result.agent_found_count == 0
    assert result.detector_found_count == 0


def test_synthesize_is_deterministic_and_order_independent():
    findings = [
        make_finding(
            finding_id="b",
            run_id="r2",
            source="agent",
            impact=2,
            frequency=2,
            fingerprint="shared",
        ),
        make_finding(
            finding_id="a",
            run_id="r1",
            source="agent",
            impact=3,
            frequency=2,
            fingerprint="shared",
        ),
        make_finding(
            finding_id="c",
            run_id="r3",
            source="axe",
            impact=3,
            frequency=3,
            fingerprint="shared",
        ),
    ]
    first = synthesize(findings)
    second = synthesize(findings)
    reversed_order = synthesize(list(reversed(findings)))
    assert first == second == reversed_order


def test_pipeline_does_not_mutate_input():
    finding = make_finding(impact=3, frequency=3, fingerprint="")
    synthesize([finding])
    assert finding.fingerprint == ""
    assert finding.severity == ""
    assert finding.run_ids == []


def test_findings_without_type_or_evidence_stay_separate():
    a = make_finding(finding_id="f1", issue_type="", evidence="")
    b = make_finding(finding_id="f2", issue_type="", evidence="")
    apply_fingerprints([a, b])
    assert a.fingerprint != b.fingerprint
