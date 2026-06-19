"""
Escalation routing — determines if a case should exit automated handling.
"""
from __future__ import annotations

from models.schemas import (
    PreflightResult, TriageResult, VisionResult, ClaimParse, OutputRow,
)
from models.enums import ClaimObject


def should_escalate(
    preflight: PreflightResult,
    triage: TriageResult | None,
    vision: VisionResult | None,
    claim: ClaimParse,
    ensemble_disagreement: bool,
    claim_object: ClaimObject,
    output_row: OutputRow | None = None,
) -> tuple[bool, list[str]]:
    """
    Returns (should_escalate, reasons_list).
    When escalated, the adjudicator still produces an OutputRow but
    'manual_review_required' is added and the case goes to the human queue.
    """
    reasons = []

    # 3-way ensemble disagreement
    if ensemble_disagreement:
        reasons.append("ensemble_disagreement")

    # ELA manipulation
    if any("possible_manipulation" in p.flags for p in preflight.per_image):
        reasons.append("possible_manipulation")

    # Screen recapture or screenshot
    if any(
        "non_original_image" in p.flags for p in preflight.per_image
    ):
        reasons.append("non_original_image")

    # High-risk history + supported claim
    if (
        preflight.history_risk_tier == "high"
        and output_row is not None
        and output_row.claim_status.value == "supported"
    ):
        reasons.append("high_risk_user_supported_claim")

    # High-severity claims on cars or laptops
    if claim_object in (ClaimObject.car, ClaimObject.laptop):
        if claim.severity_hint.value == "high":
            reasons.append("high_severity_claim")

    # Compound fraud signal
    preflight_flags = {f for p in preflight.per_image for f in p.flags}
    if "non_original_image" in preflight_flags and "possible_manipulation" in preflight_flags:
        reasons.append("compound_fraud_signal")

    return (len(reasons) > 0, reasons)
