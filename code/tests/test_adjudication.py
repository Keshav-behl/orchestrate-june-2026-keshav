"""
Golden-case unit tests for the deterministic adjudicator.
Tests every claim_status branch without any API calls.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

import pytest
from models.enums import ClaimObject, ClaimStatus, IssueType, Severity
from models.schemas import (
    PreflightResult, PerImagePreflight, VisionResult,
    PerImageVisionResult, AggregateVisionResult, VisibleIssue, ClaimParse,
)
from rules.adjudication import adjudicate


def _preflight(
    blurry=False, low_light=False, res_ok=True,
    is_screenshot=False, is_recapture=False, ela=False,
    history_tier="low", required=None, usable=True,
) -> PreflightResult:
    flags = []
    if blurry:
        flags.append("blurry_image")
    if low_light:
        flags.append("low_light_or_glare")
    if is_screenshot or is_recapture:
        flags.append("non_original_image")
    if ela:
        flags.append("possible_manipulation")

    return PreflightResult(
        per_image=[PerImagePreflight(
            image_id="img_1",
            path="img_1.jpg",
            sha256="abc123",
            phash="0000000000000000",
            blurry=blurry,
            low_light=low_light,
            resolution_ok=res_ok,
            is_screenshot=is_screenshot,
            is_screen_recapture=is_recapture,
            ela_anomaly=ela,
            flags=flags,
        )],
        history_risk_tier=history_tier,
        required_components=required or ["wide_shot", "close_up_of_damage"],
        has_any_usable_image=usable,
    )


def _vision_with_issue(
    issue_type="dent", object_part="front_bumper", severity="medium",
    confidence="high", wrong_object=False, quality_ok=True,
    depicts_claim=True, visible_parts=None,
) -> VisionResult:
    vi = VisibleIssue(
        issue_type=IssueType(issue_type),
        object_part=object_part,
        severity=Severity(severity),
        confidence=confidence,
    )
    return VisionResult(
        per_image=[PerImageVisionResult(
            image_id="img_1",
            depicts_claim_object=depicts_claim,
            visible_parts=visible_parts or [object_part],
            visible_issues=[vi],
            quality_flags=[],
            originality_concerns=[],
        )],
        aggregate=AggregateVisionResult(
            evidence_components_present=["wide_shot", "close_up_of_damage"],
            evidence_components_missing=[],
            overall_quality_ok=quality_ok,
            wrong_object_detected=wrong_object,
        ),
    )


def _vision_no_issue(
    depicts_claim=True, quality_ok=True, visible_parts=None,
    wrong_object=False, missing=None,
) -> VisionResult:
    return VisionResult(
        per_image=[PerImageVisionResult(
            image_id="img_1",
            depicts_claim_object=depicts_claim,
            visible_parts=visible_parts or ["body"],
            visible_issues=[],
            quality_flags=[],
            originality_concerns=[],
        )],
        aggregate=AggregateVisionResult(
            evidence_components_present=["wide_shot"],
            evidence_components_missing=missing or [],
            overall_quality_ok=quality_ok,
            wrong_object_detected=wrong_object,
        ),
    )


# ============================================================
# 1. Supported — damage visible and matches claim
# ============================================================
def test_supported_damage_matches():
    claim = ClaimParse(
        asserted_issue_type=IssueType.dent,
        asserted_object_part="front_bumper",
        asserts_no_damage=False,
        severity_hint=Severity.medium,
    )
    pre = _preflight()
    vision = _vision_with_issue("dent", "front_bumper", "medium")

    row = adjudicate("U001", "img_1.jpg", "dent on front bumper", ClaimObject.car,
                     pre, claim, None, vision)

    assert row.claim_status == ClaimStatus.supported
    assert row.issue_type == IssueType.dent
    assert row.object_part == "front_bumper"
    assert row.severity == Severity.medium
    assert row.valid_image is True


# ============================================================
# 2. Contradicted — wrong object shown
# ============================================================
def test_contradicted_wrong_object():
    claim = ClaimParse(asserted_issue_type=IssueType.crack, asserted_object_part="screen")
    pre = _preflight()
    vision = _vision_no_issue(depicts_claim=False, wrong_object=True)

    row = adjudicate("U002", "img_1.jpg", "laptop screen cracked", ClaimObject.laptop,
                     pre, claim, None, vision)

    assert row.claim_status == ClaimStatus.contradicted
    assert "wrong_object" in row.risk_flags


# ============================================================
# 3. Contradicted — claimed part visible but no damage there
# ============================================================
def test_contradicted_no_damage_on_claimed_part():
    claim = ClaimParse(
        asserted_issue_type=IssueType.dent,
        asserted_object_part="front_bumper",
        asserts_no_damage=False,
    )
    pre = _preflight()
    # No issues visible, but front_bumper IS visible
    vision = _vision_no_issue(visible_parts=["front_bumper"])

    row = adjudicate("U003", "img_1.jpg", "dent on front bumper", ClaimObject.car,
                     pre, claim, None, vision)

    assert row.claim_status == ClaimStatus.contradicted


# ============================================================
# 4. Not enough information — missing required component
# ============================================================
def test_not_enough_information_missing_component():
    claim = ClaimParse(asserted_issue_type=IssueType.dent, asserted_object_part="front_bumper")
    pre = _preflight(required=["wide_shot", "close_up_of_damage", "license_plate_or_vin"])

    # vision shows damage but no license plate
    vision = VisionResult(
        per_image=[PerImageVisionResult(
            image_id="img_1",
            depicts_claim_object=True,
            visible_parts=["front_bumper"],
            visible_issues=[VisibleIssue(
                issue_type=IssueType.dent, object_part="front_bumper",
                severity=Severity.medium, confidence="high",
            )],
            quality_flags=[],
            originality_concerns=[],
        )],
        aggregate=AggregateVisionResult(
            evidence_components_present=["wide_shot", "close_up_of_damage"],
            evidence_components_missing=["license_plate_or_vin"],
            overall_quality_ok=True,
            wrong_object_detected=False,
        ),
    )

    row = adjudicate("U004", "img_1.jpg", "dent on bumper", ClaimObject.car,
                     pre, claim, None, vision)

    assert row.evidence_standard_met is False
    assert "license_plate_or_vin" in row.evidence_standard_met_reason


# ============================================================
# 5. Not enough information — damage exists but not where claimed (mismatch)
# ============================================================
def test_not_enough_information_claim_mismatch():
    claim = ClaimParse(
        asserted_issue_type=IssueType.dent,
        asserted_object_part="rear_bumper",
        asserts_no_damage=False,
    )
    pre = _preflight()
    # Damage on front_bumper, not rear
    vision = _vision_with_issue("dent", "front_bumper", "medium")

    row = adjudicate("U005", "img_1.jpg", "dent on rear bumper", ClaimObject.car,
                     pre, claim, None, vision)

    assert row.claim_status == ClaimStatus.not_enough_information
    assert "claim_mismatch" in row.risk_flags


# ============================================================
# 6. Supported with high-risk history — status stays supported, flag added
# ============================================================
def test_supported_high_risk_history_keeps_status():
    claim = ClaimParse(
        asserted_issue_type=IssueType.scratch,
        asserted_object_part="door",
        asserts_no_damage=False,
    )
    pre = _preflight(history_tier="high")
    vision = _vision_with_issue("scratch", "door", "low")

    row = adjudicate("U006", "img_1.jpg", "scratch on door", ClaimObject.car,
                     pre, claim, None, vision)

    # History must NOT flip the status
    assert row.claim_status == ClaimStatus.supported
    assert "user_history_risk" in row.risk_flags
    assert "manual_review_required" in row.risk_flags


# ============================================================
# 7. Screen recapture forces valid_image=False
# ============================================================
def test_screen_recapture_forces_invalid_image():
    claim = ClaimParse(asserted_issue_type=IssueType.crack, asserted_object_part="screen")
    pre = _preflight(is_recapture=True)
    vision = _vision_with_issue("crack", "screen", "high")

    row = adjudicate("U007", "img_1.jpg", "laptop screen cracked", ClaimObject.laptop,
                     pre, claim, None, vision)

    assert row.valid_image is False
    assert "non_original_image" in row.risk_flags


# ============================================================
# 8. ELA + recapture compound case → not_enough_information + manual review
# ============================================================
def test_ela_and_recapture_compound_fraud():
    claim = ClaimParse(asserted_issue_type=IssueType.dent, asserted_object_part="front_bumper")
    pre = _preflight(is_recapture=True, ela=True)
    vision = _vision_with_issue("dent", "front_bumper", "high")

    row = adjudicate("U008", "img_1.jpg", "dent on front bumper", ClaimObject.car,
                     pre, claim, None, vision)

    assert row.claim_status == ClaimStatus.not_enough_information
    assert "non_original_image" in row.risk_flags
    assert "possible_manipulation" in row.risk_flags
    assert "manual_review_required" in row.risk_flags


# ============================================================
# 9. No-damage claim supported (claim_status = supported)
# ============================================================
def test_no_damage_claim_supported():
    claim = ClaimParse(
        asserted_issue_type=IssueType.none,
        asserted_object_part="body",
        asserts_no_damage=True,
    )
    pre = _preflight()
    vision = _vision_no_issue(visible_parts=["body"])

    row = adjudicate("U009", "img_1.jpg", "no damage on car", ClaimObject.car,
                     pre, claim, None, vision)

    assert row.claim_status == ClaimStatus.supported
    assert row.issue_type == IssueType.none


# ============================================================
# 10. Ensemble disagreement adds manual_review_required
# ============================================================
def test_ensemble_disagreement_adds_flag():
    claim = ClaimParse(asserted_issue_type=IssueType.dent, asserted_object_part="door")
    pre = _preflight()
    vision = _vision_with_issue("dent", "door", "medium")

    row = adjudicate("U010", "img_1.jpg", "dent on door", ClaimObject.car,
                     pre, claim, None, vision, ensemble_disagreement=True)

    assert "manual_review_required" in row.risk_flags


# ============================================================
# Column order validation
# ============================================================
def test_output_column_order():
    from models.enums import OUTPUT_COLUMNS
    claim = ClaimParse(asserted_issue_type=IssueType.dent, asserted_object_part="front_bumper")
    pre = _preflight()
    vision = _vision_with_issue("dent", "front_bumper", "medium")
    row = adjudicate("U001", "img_1.jpg", "dent on bumper", ClaimObject.car, pre, claim, None, vision)
    csv_dict = row.to_csv_dict()
    assert list(csv_dict.keys()) == OUTPUT_COLUMNS
