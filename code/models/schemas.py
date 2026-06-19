from __future__ import annotations

from typing import List, Optional
from pydantic import BaseModel, field_validator

from .enums import (
    ClaimObject, ClaimStatus, IssueType, Severity, RiskFlag,
    PARTS_BY_OBJECT,
)


class VisibleIssue(BaseModel):
    issue_type: IssueType
    object_part: str
    severity: Severity
    confidence: str  # low|medium|high
    region_description: str = ""


class PerImageVisionResult(BaseModel):
    image_id: str
    depicts_claim_object: bool
    visible_parts: List[str] = []
    visible_issues: List[VisibleIssue] = []
    quality_flags: List[str] = []
    originality_concerns: List[str] = []


class AggregateVisionResult(BaseModel):
    evidence_components_present: List[str] = []
    evidence_components_missing: List[str] = []
    overall_quality_ok: bool = True
    wrong_object_detected: bool = False
    notes: str = ""


class VisionResult(BaseModel):
    per_image: List[PerImageVisionResult]
    aggregate: AggregateVisionResult


class TriageResult(BaseModel):
    object_visible: str  # car|laptop|package|other|unclear
    object_match_claim: bool
    any_damage_visible: bool
    image_quality_ok: bool
    confidence: str  # low|medium|high
    early_exit: bool = False
    early_exit_reason: str = ""


class PerImagePreflight(BaseModel):
    image_id: str
    path: str
    sha256: str
    phash: str
    blurry: bool = False
    low_light: bool = False
    resolution_ok: bool = True
    is_screenshot: bool = False
    is_screen_recapture: bool = False
    moire_score: float = 0.0
    ela_anomaly: bool = False
    text_overlay: bool = False
    exif_present: bool = True
    width: int = 0
    height: int = 0
    flags: List[str] = []


class PreflightResult(BaseModel):
    per_image: List[PerImagePreflight]
    history_risk_tier: str  # low|medium|high
    history_flags: List[str] = []
    required_components: List[str] = []
    inferred_issue_family: str = "unknown"
    has_any_usable_image: bool = True


class ClaimParse(BaseModel):
    asserted_issue_type: IssueType = IssueType.unknown
    asserted_object_part: str = "unknown"
    asserts_no_damage: bool = False
    severity_hint: Severity = Severity.unknown
    raw_quote: str = ""


class OutputRow(BaseModel):
    user_id: str
    image_paths: str
    user_claim: str
    claim_object: ClaimObject
    evidence_standard_met: bool
    evidence_standard_met_reason: str
    risk_flags: str
    issue_type: IssueType
    object_part: str
    claim_status: ClaimStatus
    claim_status_justification: str
    supporting_image_ids: str
    valid_image: bool
    severity: Severity

    @field_validator("object_part")
    @classmethod
    def _validate_part(cls, v, info):
        co = info.data.get("claim_object")
        if co and v not in PARTS_BY_OBJECT.get(co, set()):
            return "unknown"
        return v

    def to_csv_dict(self) -> dict:
        d = self.model_dump()
        d["evidence_standard_met"] = "true" if self.evidence_standard_met else "false"
        d["valid_image"] = "true" if self.valid_image else "false"
        d["claim_object"] = self.claim_object.value
        d["claim_status"] = self.claim_status.value
        d["issue_type"] = self.issue_type.value
        d["severity"] = self.severity.value
        return d


class EscalationEvent(BaseModel):
    claim_id: str
    user_id: str
    reasons: List[str]
    timestamp: str
    pipeline_trace: dict = {}
    image_sha256s: List[str] = []
    flags: List[str] = []
    claim_parse: Optional[dict] = None
    vision_response: Optional[dict] = None
    output_row: Optional[dict] = None
    human_decision: Optional[str] = None
    reviewer_notes: Optional[str] = None
