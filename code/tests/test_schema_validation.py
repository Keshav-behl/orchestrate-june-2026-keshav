"""Tests for schema validation and enum boundaries."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

import pytest
from models.enums import OUTPUT_COLUMNS, ClaimObject, ClaimStatus, IssueType, Severity
from models.schemas import OutputRow


def test_output_columns_matches_spec():
    """OUTPUT_COLUMNS must have exactly 14 items in the specified order."""
    expected = [
        "user_id", "image_paths", "user_claim", "claim_object",
        "evidence_standard_met", "evidence_standard_met_reason", "risk_flags",
        "issue_type", "object_part", "claim_status", "claim_status_justification",
        "supporting_image_ids", "valid_image", "severity",
    ]
    assert OUTPUT_COLUMNS == expected, f"Column order mismatch: {OUTPUT_COLUMNS}"


def test_output_row_serializes_to_correct_columns():
    row = OutputRow(
        user_id="U001",
        image_paths="img1.jpg",
        user_claim="test claim",
        claim_object=ClaimObject.car,
        evidence_standard_met=True,
        evidence_standard_met_reason="All present",
        risk_flags="none",
        issue_type=IssueType.dent,
        object_part="front_bumper",
        claim_status=ClaimStatus.supported,
        claim_status_justification="Dent visible on front_bumper.",
        supporting_image_ids="img1",
        valid_image=True,
        severity=Severity.medium,
    )
    d = row.to_csv_dict()
    assert list(d.keys()) == OUTPUT_COLUMNS
    assert d["evidence_standard_met"] == "true"
    assert d["valid_image"] == "true"


def test_invalid_object_part_coerced_to_unknown():
    row = OutputRow(
        user_id="U001",
        image_paths="img1.jpg",
        user_claim="test",
        claim_object=ClaimObject.car,
        evidence_standard_met=False,
        evidence_standard_met_reason="",
        risk_flags="none",
        issue_type=IssueType.dent,
        object_part="invalid_part_xyz",  # not in CAR_PARTS
        claim_status=ClaimStatus.not_enough_information,
        claim_status_justification="",
        supporting_image_ids="none",
        valid_image=False,
        severity=Severity.unknown,
    )
    assert row.object_part == "unknown"


def test_claim_status_enum_values():
    assert ClaimStatus.supported.value == "supported"
    assert ClaimStatus.contradicted.value == "contradicted"
    assert ClaimStatus.not_enough_information.value == "not_enough_information"


def test_issue_type_enum_completeness():
    expected = {
        "dent", "scratch", "crack", "glass_shatter", "broken_part",
        "missing_part", "torn_packaging", "crushed_packaging",
        "water_damage", "stain", "none", "unknown",
    }
    actual = {it.value for it in IssueType}
    assert actual == expected
