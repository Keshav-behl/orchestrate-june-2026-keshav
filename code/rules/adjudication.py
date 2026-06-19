"""
Deterministic adjudicator — Stage 5.

Pure function: adjudicate(...) → OutputRow.
Every branch is unit-testable. No LLM calls here.

MANTRA:
  Images are the primary source of truth.
  History shapes who reviews, NOT what decision is made.
"""
from __future__ import annotations

from models.enums import (
    ClaimObject, ClaimStatus, IssueType, Severity, RiskFlag,
    PARTS_BY_OBJECT, OUTPUT_COLUMNS,
)
from models.schemas import (
    PreflightResult, TriageResult, VisionResult, ClaimParse, OutputRow,
)

SEV_ORDER = {
    Severity.none: 0,
    Severity.low: 1,
    Severity.medium: 2,
    Severity.high: 3,
    Severity.unknown: -1,
}


def _max_sev(items: list[Severity]) -> Severity:
    real = [s for s in items if s in SEV_ORDER and SEV_ORDER[s] >= 0]
    if not real:
        return Severity.unknown
    return max(real, key=lambda s: SEV_ORDER[s])


def _join_flags(flags: set[str]) -> str:
    cleaned = {f for f in flags if f and f != "none"}
    return ";".join(sorted(cleaned)) if cleaned else "none"


def _missing_components(required: list[str], present: list[str]) -> list[str]:
    p = {x.lower() for x in present}
    return [r for r in required if r.lower() not in p]


def _fallback_row(
    user_id: str, image_paths: str, user_claim: str,
    claim_object: ClaimObject, flags: set[str], reason: str,
) -> OutputRow:
    """Returns a not_enough_information row for error cases."""
    return OutputRow(
        user_id=user_id,
        image_paths=image_paths,
        user_claim=user_claim,
        claim_object=claim_object,
        evidence_standard_met=False,
        evidence_standard_met_reason="Pipeline error: " + reason,
        risk_flags=_join_flags(flags | {"manual_review_required"}),
        issue_type=IssueType.unknown,
        object_part="unknown",
        claim_status=ClaimStatus.not_enough_information,
        claim_status_justification=(
            "Automated review could not complete. Routed for human review."
        ),
        supporting_image_ids="none",
        valid_image=False,
        severity=Severity.unknown,
    )


def adjudicate(
    user_id: str,
    image_paths: str,
    user_claim: str,
    claim_object: ClaimObject,
    preflight: PreflightResult,
    claim: ClaimParse,
    triage: TriageResult | None,
    vision: VisionResult | None,
    ensemble_disagreement: bool = False,
) -> OutputRow:

    flags: set[str] = set()

    # --- Collect preflight flags ---
    for p in preflight.per_image:
        for f in p.flags:
            flags.add(f)
    if preflight.history_risk_tier == "high":
        flags.add("user_history_risk")

    # --- Triage early-exit (no vision call made) ---
    if triage is not None and triage.early_exit:
        if "wrong_object" in triage.early_exit_reason:
            flags.add("wrong_object")
            justification = (
                f"Submitted images depict a '{triage.object_visible}' rather than "
                f"the claimed '{claim_object.value}'."
            )
            return OutputRow(
                user_id=user_id,
                image_paths=image_paths,
                user_claim=user_claim,
                claim_object=claim_object,
                evidence_standard_met=False,
                evidence_standard_met_reason=(
                    "Wrong object submitted; cannot evaluate claim."
                ),
                risk_flags=_join_flags(flags),
                issue_type=IssueType.unknown,
                object_part="unknown",
                claim_status=ClaimStatus.contradicted,
                claim_status_justification=justification,
                supporting_image_ids=";".join(
                    p.image_id for p in preflight.per_image
                ),
                valid_image=True,
                severity=Severity.unknown,
            )
        # Quality-based early exit
        return OutputRow(
            user_id=user_id,
            image_paths=image_paths,
            user_claim=user_claim,
            claim_object=claim_object,
            evidence_standard_met=False,
            evidence_standard_met_reason=(
                "Image set is not usable for automated review."
            ),
            risk_flags=_join_flags(flags),
            issue_type=IssueType.unknown,
            object_part="unknown",
            claim_status=ClaimStatus.not_enough_information,
            claim_status_justification=(
                "Image set does not provide clear evidence for automated review."
            ),
            supporting_image_ids="none",
            valid_image=False,
            severity=Severity.unknown,
        )

    # --- No vision result (error case) ---
    if vision is None:
        return _fallback_row(
            user_id, image_paths, user_claim, claim_object, flags,
            "vision stage failed",
        )

    # --- Step A: valid_image ---
    has_recapture = any(
        p.is_screen_recapture or p.is_screenshot for p in preflight.per_image
    )
    valid_image = (
        preflight.has_any_usable_image
        and vision.aggregate.overall_quality_ok
        and not has_recapture
    )

    # --- Collect vision quality flags ---
    for pi in vision.per_image:
        for qf in pi.quality_flags:
            if qf in {f.value for f in RiskFlag}:
                flags.add(qf)

    if vision.aggregate.wrong_object_detected:
        flags.add("wrong_object")

    # --- Step B: evidence_standard_met ---
    required = preflight.required_components or ["wide_shot", "close_up_of_damage"]
    missing = _missing_components(required, vision.aggregate.evidence_components_present)
    vmissing = set(missing) | set(vision.aggregate.evidence_components_missing)
    # Remove anything that is also in present
    vmissing -= set(vision.aggregate.evidence_components_present)

    if not vmissing and valid_image:
        evidence_met = True
        present_str = ", ".join(vision.aggregate.evidence_components_present[:4])
        evidence_reason = f"Required views present: {present_str}"
    else:
        evidence_met = False
        if vmissing:
            evidence_reason = "Missing required views: " + ", ".join(sorted(vmissing))
        else:
            evidence_reason = "Image set not usable for automated review."

    # --- Step C: Aggregate visible issues ---
    all_issues: list[tuple[str, object]] = []
    for pi in vision.per_image:
        for vi in pi.visible_issues:
            all_issues.append((pi.image_id, vi))

    # --- Step D: issue_type and object_part ---
    if not all_issues:
        if claim.asserts_no_damage and valid_image:
            issue_type = IssueType.none
            visible_parts = [
                p for pi in vision.per_image for p in pi.visible_parts
            ]
            object_part = (
                claim.asserted_object_part
                if claim.asserted_object_part != "unknown"
                else (visible_parts[0] if visible_parts else "unknown")
            )
        else:
            issue_type = IssueType.unknown
            object_part = claim.asserted_object_part or "unknown"
            if valid_image:
                flags.add("damage_not_visible")
    else:
        matches_claimed_part = [
            (iid, vi) for iid, vi in all_issues
            if vi.object_part == claim.asserted_object_part
        ]
        pool = matches_claimed_part if matches_claimed_part else all_issues
        chosen_iid, chosen_vi = max(
            pool, key=lambda kv: SEV_ORDER.get(kv[1].severity, -1)
        )
        issue_type = chosen_vi.issue_type
        object_part = chosen_vi.object_part

    # Validate part is in enum for this object
    if object_part not in PARTS_BY_OBJECT[claim_object]:
        object_part = "unknown"

    # --- Step E: claim_status ---
    if vision.aggregate.wrong_object_detected:
        claim_status = ClaimStatus.contradicted

    elif claim.asserts_no_damage:
        if not all_issues and valid_image:
            claim_status = ClaimStatus.supported
        elif all_issues:
            claim_status = ClaimStatus.contradicted
        else:
            claim_status = ClaimStatus.not_enough_information

    else:
        # Claim asserts damage
        relevant = [
            (iid, vi) for iid, vi in all_issues
            if (
                vi.object_part == claim.asserted_object_part
                or claim.asserted_object_part in {"unknown", "body"}
            ) and (
                claim.asserted_issue_type in {IssueType.unknown, IssueType.none}
                or vi.issue_type == claim.asserted_issue_type
            )
        ]
        if relevant:
            claim_status = ClaimStatus.supported
        elif all_issues and valid_image:
            # Damage exists but not where claimed
            claim_status = ClaimStatus.not_enough_information
            flags.add("claim_mismatch")
        elif not all_issues and valid_image and claim.asserted_object_part != "unknown":
            visible_parts = {p for pi in vision.per_image for p in pi.visible_parts}
            if claim.asserted_object_part in visible_parts:
                claim_status = ClaimStatus.contradicted
            else:
                claim_status = ClaimStatus.not_enough_information
                flags.add("wrong_object_part")
        else:
            claim_status = ClaimStatus.not_enough_information

    # --- Step F: History soft-override ---
    # History NEVER changes claim_status. It only adds flags and routes to human review.
    if preflight.history_risk_tier == "high" and claim_status == ClaimStatus.supported:
        flags.add("manual_review_required")
    if ensemble_disagreement:
        flags.add("manual_review_required")
    if has_recapture:
        flags.add("non_original_image")

    # Compound fraud signal: both non_original + manipulation → not_enough_information
    if "non_original_image" in flags and "possible_manipulation" in flags:
        claim_status = ClaimStatus.not_enough_information
        flags.add("manual_review_required")

    # --- Step G: supporting_image_ids ---
    if claim_status == ClaimStatus.supported:
        if claim.asserts_no_damage:
            supporting = [
                pi.image_id for pi in vision.per_image
                if not pi.visible_issues and pi.depicts_claim_object
            ]
        else:
            supporting = sorted({
                iid for iid, vi in all_issues
                if (
                    vi.object_part == claim.asserted_object_part
                    or claim.asserted_object_part in {"unknown", "body"}
                ) and (
                    claim.asserted_issue_type in {IssueType.unknown, IssueType.none}
                    or vi.issue_type == claim.asserted_issue_type
                )
            })
        supporting_str = ";".join(supporting) if supporting else "none"

    elif claim_status == ClaimStatus.contradicted:
        if vision.aggregate.wrong_object_detected:
            supporting = [
                pi.image_id for pi in vision.per_image
                if not pi.depicts_claim_object
            ]
        else:
            supporting = [
                pi.image_id for pi in vision.per_image
                if claim.asserted_object_part in pi.visible_parts
                and not pi.visible_issues
            ]
        supporting_str = ";".join(supporting) if supporting else "none"

    else:
        supporting_str = "none"

    # --- Step H: severity ---
    if issue_type == IssueType.none:
        severity = Severity.none
    elif issue_type == IssueType.unknown:
        severity = Severity.unknown
    elif claim_status == ClaimStatus.not_enough_information and issue_type == IssueType.unknown:
        severity = Severity.unknown
    else:
        supporting_ids = (
            set(supporting_str.split(";")) if supporting_str != "none" else set()
        )
        relevant_sev = [
            vi.severity for iid, vi in all_issues
            if iid in supporting_ids and vi.issue_type == issue_type
        ]
        if not relevant_sev:
            relevant_sev = [vi.severity for _, vi in all_issues if vi.issue_type == issue_type]
        severity = _max_sev(relevant_sev) if relevant_sev else Severity.unknown

    # --- Step I: justification ---
    if claim_status == ClaimStatus.supported:
        if issue_type == IssueType.none:
            justification = (
                f"{supporting_str} clearly show the {object_part} with no visible damage, "
                f"consistent with the user's claim."
            )
        else:
            justification = (
                f"{supporting_str} show a {issue_type.value} on the {object_part}, "
                f"matching the user's claim."
            )
    elif claim_status == ClaimStatus.contradicted:
        if vision.aggregate.wrong_object_detected:
            justification = (
                f"Submitted images depict a different object than the claimed "
                f"'{claim_object.value}'."
            )
        else:
            issue_desc = (
                claim.asserted_issue_type.value
                if claim.asserted_issue_type != IssueType.unknown
                else "damage"
            )
            justification = (
                f"{supporting_str} clearly show the {object_part} with no visible "
                f"{issue_desc}."
            )
    else:
        if vmissing:
            justification = (
                f"Image set does not provide a clear view of {object_part}; "
                f"missing: {', '.join(sorted(vmissing))}."
            )
        else:
            issue_desc = (
                claim.asserted_issue_type.value
                if claim.asserted_issue_type != IssueType.unknown
                else "damage"
            )
            justification = (
                f"Image evidence is inconclusive for the asserted {issue_desc} "
                f"on {object_part}."
            )

    if flags & {"manual_review_required"}:
        justification += " Routed for human review."

    return OutputRow(
        user_id=user_id,
        image_paths=image_paths,
        user_claim=user_claim,
        claim_object=claim_object,
        evidence_standard_met=evidence_met,
        evidence_standard_met_reason=evidence_reason,
        risk_flags=_join_flags(flags),
        issue_type=issue_type,
        object_part=object_part,
        claim_status=claim_status,
        claim_status_justification=justification,
        supporting_image_ids=supporting_str,
        valid_image=valid_image,
        severity=severity,
    )
