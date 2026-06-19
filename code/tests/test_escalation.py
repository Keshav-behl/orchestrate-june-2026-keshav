"""Tests for escalation routing logic."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

import asyncio
import pytest
from models.enums import ClaimObject, ClaimStatus, IssueType, Severity
from models.schemas import (
    PreflightResult, PerImagePreflight, ClaimParse, AggregateVisionResult,
    VisionResult, PerImageVisionResult, VisibleIssue, OutputRow,
)
from pipeline.escalation import should_escalate


def _make_preflight(flags=None, history_tier="low") -> PreflightResult:
    f = flags or []
    return PreflightResult(
        per_image=[PerImagePreflight(
            image_id="img_1", path="img_1.jpg", sha256="abc", phash="000",
            flags=f,
        )],
        history_risk_tier=history_tier,
        required_components=["wide_shot"],
        has_any_usable_image=True,
    )


def _make_output_row(status: ClaimStatus) -> OutputRow:
    return OutputRow(
        user_id="U001", image_paths="img.jpg", user_claim="test",
        claim_object=ClaimObject.car,
        evidence_standard_met=True,
        evidence_standard_met_reason="ok",
        risk_flags="none",
        issue_type=IssueType.dent,
        object_part="front_bumper",
        claim_status=status,
        claim_status_justification="test",
        supporting_image_ids="img_1",
        valid_image=True,
        severity=Severity.medium,
    )


def test_no_escalation_clean_case():
    pre = _make_preflight()
    claim = ClaimParse(asserted_issue_type=IssueType.dent, severity_hint=Severity.medium)
    row = _make_output_row(ClaimStatus.supported)
    esc, reasons = should_escalate(pre, None, None, claim, False, ClaimObject.car, row)
    assert not esc
    assert reasons == []


def test_escalation_on_manipulation():
    pre = _make_preflight(flags=["possible_manipulation"])
    claim = ClaimParse()
    esc, reasons = should_escalate(pre, None, None, claim, False, ClaimObject.car)
    assert esc
    assert "possible_manipulation" in reasons


def test_escalation_on_non_original():
    pre = _make_preflight(flags=["non_original_image"])
    claim = ClaimParse()
    esc, reasons = should_escalate(pre, None, None, claim, False, ClaimObject.laptop)
    assert esc
    assert "non_original_image" in reasons


def test_escalation_on_ensemble_disagreement():
    pre = _make_preflight()
    claim = ClaimParse()
    esc, reasons = should_escalate(pre, None, None, claim, True, ClaimObject.car)
    assert esc
    assert "ensemble_disagreement" in reasons


def test_escalation_high_risk_supported():
    pre = _make_preflight(history_tier="high")
    claim = ClaimParse()
    row = _make_output_row(ClaimStatus.supported)
    esc, reasons = should_escalate(pre, None, None, claim, False, ClaimObject.car, row)
    assert esc
    assert "high_risk_user_supported_claim" in reasons


def test_escalation_high_severity_car():
    pre = _make_preflight()
    claim = ClaimParse(severity_hint=Severity.high)
    esc, reasons = should_escalate(pre, None, None, claim, False, ClaimObject.car)
    assert esc
    assert "high_severity_claim" in reasons


def test_escalation_compound_fraud():
    pre = _make_preflight(flags=["non_original_image", "possible_manipulation"])
    claim = ClaimParse()
    esc, reasons = should_escalate(pre, None, None, claim, False, ClaimObject.car)
    assert esc
    assert "compound_fraud_signal" in reasons


def test_no_escalation_high_severity_package():
    """High severity on package should NOT trigger high_severity_claim escalation."""
    pre = _make_preflight()
    claim = ClaimParse(severity_hint=Severity.high)
    esc, reasons = should_escalate(pre, None, None, claim, False, ClaimObject.package)
    # Package doesn't trigger high_severity_claim; other reasons may still apply
    assert "high_severity_claim" not in reasons
