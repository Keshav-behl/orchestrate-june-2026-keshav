"""
Stage 4 — Self-consistency ensemble for hard cases.
Runs two additional Sonnet calls in parallel with different framings,
then majority-votes per field.
"""
from __future__ import annotations

import asyncio
from collections import Counter
from pathlib import Path

from models.enums import ClaimObject
from models.schemas import VisionResult, PreflightResult, ClaimParse, AggregateVisionResult, PerImageVisionResult
from vision.prompts import VISION_SYSTEM_REVERSED
from .stage3_vision import run_vision


def is_hard_case(vision: VisionResult, claim: ClaimParse) -> bool:
    """Decide whether this case needs self-consistency ensemble."""
    if not vision.aggregate.overall_quality_ok:
        return True
    if any(
        vi.confidence == "low"
        for pi in vision.per_image
        for vi in pi.visible_issues
    ):
        return True
    if vision.aggregate.evidence_components_missing:
        return True
    if claim.asserts_no_damage and any(pi.visible_issues for pi in vision.per_image):
        return True
    if (
        not claim.asserts_no_damage
        and claim.asserted_issue_type.value not in ("unknown", "none")
        and not any(pi.visible_issues for pi in vision.per_image)
    ):
        return True
    return False


def _merge(results: list[VisionResult]) -> tuple[VisionResult, bool]:
    """Per-field majority vote. Returns (merged_result, has_disagreement)."""
    primary = results[0]
    disagreement = False

    by_id: dict[str, list] = {}
    for r in results:
        for pi in r.per_image:
            by_id.setdefault(pi.image_id, []).append(pi)

    merged_per_image = []
    for iid, group in by_id.items():
        # depicts_claim_object: majority
        votes = Counter(p.depicts_claim_object for p in group)
        depicts = votes.most_common(1)[0][0]
        if len(set(votes)) > 1:
            disagreement = True

        # visible_parts: union across all runs
        vp = sorted({x for p in group for x in p.visible_parts})

        # visible_issues: only those appearing in >= 2 of 3 runs (by signature)
        sigs: Counter = Counter()
        rep = {}
        for p in group:
            for vi in p.visible_issues:
                key = (vi.issue_type, vi.object_part)
                sigs[key] += 1
                rep.setdefault(key, vi)
        agreed_issues = [rep[k] for k, c in sigs.items() if c >= 2]
        if not agreed_issues and sigs:
            disagreement = True

        # quality/originality flags: union
        qf = sorted({x for p in group for x in p.quality_flags})
        oc = sorted({x for p in group for x in p.originality_concerns})

        merged_per_image.append(PerImageVisionResult(
            image_id=iid,
            depicts_claim_object=depicts,
            visible_parts=vp,
            visible_issues=agreed_issues,
            quality_flags=qf,
            originality_concerns=oc,
        ))

    # Aggregate
    pres = sorted({x for r in results for x in r.aggregate.evidence_components_present})
    miss = sorted({x for r in results for x in r.aggregate.evidence_components_missing})
    miss = [m for m in miss if m not in pres]

    quality_votes = Counter(r.aggregate.overall_quality_ok for r in results)
    overall_q = quality_votes.most_common(1)[0][0]
    if len(set(quality_votes)) > 1:
        disagreement = True

    wrong_votes = Counter(r.aggregate.wrong_object_detected for r in results)
    wrong = wrong_votes.most_common(1)[0][0]
    if len(set(wrong_votes)) > 1:
        disagreement = True

    merged = VisionResult(
        per_image=merged_per_image,
        aggregate=AggregateVisionResult(
            evidence_components_present=pres,
            evidence_components_missing=miss,
            overall_quality_ok=overall_q,
            wrong_object_detected=wrong,
            notes="ensemble-merged",
        ),
    )
    return merged, disagreement


async def run_ensemble(
    claim_object: ClaimObject,
    user_claim: str,
    image_paths: list[Path],
    preflight: PreflightResult,
    primary: VisionResult,
) -> tuple[VisionResult, bool]:
    """Run 2 additional variants in parallel, then merge."""
    b_task = run_vision(
        claim_object, user_claim, image_paths, preflight,
        system_override=VISION_SYSTEM_REVERSED,
        cache_label="variant_b",
    )
    c_task = run_vision(
        claim_object, user_claim, image_paths, preflight,
        shuffle=True,
        cache_label="variant_c",
    )
    b, c = await asyncio.gather(b_task, c_task)
    return _merge([primary, b, c])
