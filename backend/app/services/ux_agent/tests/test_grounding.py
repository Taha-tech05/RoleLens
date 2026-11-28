"""Code-level groundedness rules for UX findings."""
from __future__ import annotations

from app.services.ux_agent.grounding import check_groundedness
from app.services.ux_agent.kb_loader import load_kb
from app.services.ux_agent.schemas import RetrievedChunk, UXFindingDraft


def _retrieval() -> list[RetrievedChunk]:
    wanted = {"N2-01", "N2-02", "N5-01"}
    picked = [chunk for chunk in load_kb() if chunk.chunk_id in wanted]
    return [
        RetrievedChunk(**chunk.model_dump(), score=1.0, rank=index)
        for index, chunk in enumerate(picked, start=1)
    ]


def _draft(**overrides) -> UXFindingDraft:
    base = dict(
        heuristic="N2",
        issue_type="jargon",
        element="page",
        evidence="Unexplained jargon in the label.",
        severity=None,
        cited_chunk_ids=["N2-01"],
    )
    base.update(overrides)
    return UXFindingDraft(**base)


def test_no_citation_is_dropped():
    draft = UXFindingDraft.model_construct(
        heuristic="N2",
        issue_type="jargon",
        element="page",
        evidence="No citation.",
        severity=None,
        cited_chunk_ids=[],
    )
    result = check_groundedness([draft], _retrieval())
    assert result.kept == []
    assert result.dropped[0].reason == "no_citation"
    assert result.counts["dropped_no_citation"] == 1


def test_unknown_chunk_id_is_dropped():
    result = check_groundedness([_draft(cited_chunk_ids=["N2-99"])], _retrieval())
    assert result.kept == []
    assert result.dropped[0].reason == "unknown_chunk_id"
    assert result.counts["dropped_unknown_chunk_id"] == 1


def test_heuristic_mismatch_is_flagged_but_kept():
    result = check_groundedness([_draft(heuristic="N5", cited_chunk_ids=["N2-01"])], _retrieval())
    assert len(result.kept) == 1
    assert any(issue.reason == "heuristic_mismatch" for issue in result.flagged)
    assert result.counts["flagged_heuristic_mismatch"] == 1


def test_unknown_element_is_flagged_and_replaced_with_page():
    result = check_groundedness(
        [_draft(element="ghost")],
        _retrieval(),
        element_ids={"e1"},
    )
    assert len(result.kept) == 1
    assert result.kept[0].element == "page"
    assert any(issue.reason == "element_not_found" for issue in result.flagged)
    assert result.counts["flagged_element_not_found"] == 1


def test_sixth_valid_finding_is_over_cap():
    drafts = [_draft() for _ in range(6)]
    result = check_groundedness(drafts, _retrieval(), max_findings=5)
    assert len(result.kept) == 5
    assert [issue.reason for issue in result.dropped] == ["over_cap"]
    assert result.counts["dropped_over_cap"] == 1
