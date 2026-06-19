from enum import Enum


class ClaimObject(str, Enum):
    car = "car"
    laptop = "laptop"
    package = "package"


class ClaimStatus(str, Enum):
    supported = "supported"
    contradicted = "contradicted"
    not_enough_information = "not_enough_information"


class IssueType(str, Enum):
    dent = "dent"
    scratch = "scratch"
    crack = "crack"
    glass_shatter = "glass_shatter"
    broken_part = "broken_part"
    missing_part = "missing_part"
    torn_packaging = "torn_packaging"
    crushed_packaging = "crushed_packaging"
    water_damage = "water_damage"
    stain = "stain"
    none = "none"
    unknown = "unknown"


class Severity(str, Enum):
    none = "none"
    low = "low"
    medium = "medium"
    high = "high"
    unknown = "unknown"


class RiskFlag(str, Enum):
    none = "none"
    blurry_image = "blurry_image"
    cropped_or_obstructed = "cropped_or_obstructed"
    low_light_or_glare = "low_light_or_glare"
    wrong_angle = "wrong_angle"
    wrong_object = "wrong_object"
    wrong_object_part = "wrong_object_part"
    damage_not_visible = "damage_not_visible"
    claim_mismatch = "claim_mismatch"
    possible_manipulation = "possible_manipulation"
    non_original_image = "non_original_image"
    text_instruction_present = "text_instruction_present"
    user_history_risk = "user_history_risk"
    manual_review_required = "manual_review_required"


CAR_PARTS = {
    "front_bumper", "rear_bumper", "door", "hood", "windshield",
    "side_mirror", "headlight", "taillight", "fender", "quarter_panel",
    "body", "unknown",
}
LAPTOP_PARTS = {
    "screen", "keyboard", "trackpad", "hinge", "lid", "corner",
    "port", "base", "body", "unknown",
}
PACKAGE_PARTS = {
    "box", "package_corner", "package_side", "seal", "label",
    "contents", "item", "unknown",
}

PARTS_BY_OBJECT = {
    ClaimObject.car: CAR_PARTS,
    ClaimObject.laptop: LAPTOP_PARTS,
    ClaimObject.package: PACKAGE_PARTS,
}

OUTPUT_COLUMNS = [
    "user_id",
    "image_paths",
    "user_claim",
    "claim_object",
    "evidence_standard_met",
    "evidence_standard_met_reason",
    "risk_flags",
    "issue_type",
    "object_part",
    "claim_status",
    "claim_status_justification",
    "supporting_image_ids",
    "valid_image",
    "severity",
]

ISSUE_FAMILY = {
    IssueType.dent: "dent or scratch",
    IssueType.scratch: "dent or scratch",
    IssueType.crack: "crack",
    IssueType.glass_shatter: "glass damage",
    IssueType.broken_part: "broken part",
    IssueType.missing_part: "missing part",
    IssueType.torn_packaging: "packaging damage",
    IssueType.crushed_packaging: "packaging damage",
    IssueType.water_damage: "water damage",
    IssueType.stain: "stain",
    IssueType.none: "no damage",
    IssueType.unknown: "unknown",
}

VALID_RISK_FLAGS = {f.value for f in RiskFlag}
VALID_ISSUE_TYPES = {i.value for i in IssueType}
VALID_SEVERITIES = {s.value for s in Severity}
VALID_CLAIM_STATUSES = {c.value for c in ClaimStatus}
VALID_CLAIM_OBJECTS = {o.value for o in ClaimObject}
