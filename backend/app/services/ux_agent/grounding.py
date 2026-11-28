"""Code-level groundedness checks: no finding survives with an uncited/unknown chunk."""
from __future__ import annotations

from dataclasses import dataclass, field

from .schemas import GroundingIssue, RetrievedChunk, UXFindingDraft

MAX_FINDINGS_PER_SCREEN = 5


@dataclass
class GroundingResult:
    kept: list[UXFindingDraft] = field(default_factory=list)
    dropped: list[GroundingIssue] = field(default_factory=list)
    flagged: list[GroundingIssue] = field(default_factory=list)
    counts: dict[str, int] = field(default_factory=dict)


def check_groundedness(
    drafts: list[UXFindingDraft],
    retrieval: list[RetrievedChunk],
    element_ids: set[str] | None = None,
    max_findings: int = MAX_FINDINGS_PER_SCREEN,
) -> GroundingResult:
    retrieved_ids = {chunk.chunk_id for chunk in retrieval}
    chunk_heuristic = {chunk.chunk_id: chunk.heuristic for chunk in retrieval}
    allowed_elements = set(element_ids or set()) | {"page"}
    result = GroundingResult()
    result.counts = {
        "proposed": len(drafts),
        "kept": 0,
        "dropped": 0,
        "flagged": 0,
        "dropped_no_citation": 0,
        "dropped_unknown_chunk_id": 0,
        "dropped_over_cap": 0,
        "flagged_partially_ungrounded": 0,
        "flagged_heuristic_mismatch": 0,
        "flagged_duplicate_citation": 0,
        "flagged_element_not_found": 0,
    }

    for draft in drafts:
        raw = draft.model_dump()
        unique = list(dict.fromkeys(draft.cited_chunk_ids))
        if len(unique) != len(draft.cited_chunk_ids):
            result.flagged.append(GroundingIssue(reason="duplicate_citation", raw=raw))
            result.counts["flagged_duplicate_citation"] += 1

        if not unique:
            result.dropped.append(GroundingIssue(reason="no_citation", raw=raw))
            result.counts["dropped_no_citation"] += 1
            continue

        valid = [chunk_id for chunk_id in unique if chunk_id in retrieved_ids]
        unknown = [chunk_id for chunk_id in unique if chunk_id not in retrieved_ids]
        if not valid:
            result.dropped.append(GroundingIssue(reason="unknown_chunk_id", raw=raw))
            result.counts["dropped_unknown_chunk_id"] += 1
            continue
        if unknown:
            result.flagged.append(GroundingIssue(reason="partially_ungrounded", raw=raw))
            result.counts["flagged_partially_ungrounded"] += 1

        if any(chunk_heuristic.get(chunk_id) != draft.heuristic for chunk_id in valid):
            result.flagged.append(GroundingIssue(reason="heuristic_mismatch", raw=raw))
            result.counts["flagged_heuristic_mismatch"] += 1

        element = draft.element
        if element not in allowed_elements:
            result.flagged.append(GroundingIssue(reason="element_not_found", raw=raw))
            result.counts["flagged_element_not_found"] += 1
            element = "page"

        if len(result.kept) >= max_findings:
            result.dropped.append(GroundingIssue(reason="over_cap", raw=raw))
            result.counts["dropped_over_cap"] += 1
            continue

        result.kept.append(draft.model_copy(update={"cited_chunk_ids": valid, "element": element}))

    result.counts["kept"] = len(result.kept)
    result.counts["dropped"] = len(result.dropped)
    result.counts["flagged"] = len(result.flagged)
    return result
