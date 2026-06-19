"""
Anthropic tool_use schemas — force structured JSON output from the VLMs.
"""

TRIAGE_TOOL = {
    "name": "submit_triage",
    "description": "Submit triage analysis for the claim images.",
    "input_schema": {
        "type": "object",
        "properties": {
            "object_visible": {
                "type": "string",
                "enum": ["car", "laptop", "package", "other", "unclear"],
            },
            "object_match_claim": {"type": "boolean"},
            "any_damage_visible": {"type": "boolean"},
            "image_quality_ok": {"type": "boolean"},
            "appears_recaptured_from_screen": {"type": "boolean"},
            "confidence": {"type": "string", "enum": ["low", "medium", "high"]},
            "brief_note": {"type": "string"},
        },
        "required": [
            "object_visible", "object_match_claim", "any_damage_visible",
            "image_quality_ok", "appears_recaptured_from_screen", "confidence",
        ],
    },
}

ISSUE_ENUM = [
    "dent", "scratch", "crack", "glass_shatter", "broken_part",
    "missing_part", "torn_packaging", "crushed_packaging",
    "water_damage", "stain", "none", "unknown",
]
SEVERITY_ENUM = ["none", "low", "medium", "high", "unknown"]
CONFIDENCE_ENUM = ["low", "medium", "high"]

QUALITY_FLAG_ENUM = [
    "blurry_image", "cropped_or_obstructed", "low_light_or_glare",
    "wrong_angle", "damage_not_visible",
]

ORIGINALITY_CONCERN_ENUM = [
    "screenshot", "screen_recapture", "watermark_present",
    "stock_photo_likely", "ai_generated_likely", "heavy_compression",
]


def build_vision_tool(parts: list[str]) -> dict:
    """Build the forensic vision tool schema restricted to the given object's parts."""
    return {
        "name": "submit_vision_analysis",
        "description": "Submit a structured visual analysis of every submitted image.",
        "input_schema": {
            "type": "object",
            "properties": {
                "per_image": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "image_id": {"type": "string"},
                            "depicts_claim_object": {"type": "boolean"},
                            "visible_parts": {
                                "type": "array",
                                "items": {"type": "string", "enum": parts},
                            },
                            "visible_issues": {
                                "type": "array",
                                "items": {
                                    "type": "object",
                                    "properties": {
                                        "issue_type": {
                                            "type": "string",
                                            "enum": ISSUE_ENUM,
                                        },
                                        "object_part": {
                                            "type": "string",
                                            "enum": parts,
                                        },
                                        "severity": {
                                            "type": "string",
                                            "enum": SEVERITY_ENUM,
                                        },
                                        "confidence": {
                                            "type": "string",
                                            "enum": CONFIDENCE_ENUM,
                                        },
                                        "region_description": {"type": "string"},
                                    },
                                    "required": [
                                        "issue_type", "object_part",
                                        "severity", "confidence",
                                    ],
                                },
                            },
                            "quality_flags": {
                                "type": "array",
                                "items": {
                                    "type": "string",
                                    "enum": QUALITY_FLAG_ENUM,
                                },
                            },
                            "originality_concerns": {
                                "type": "array",
                                "items": {
                                    "type": "string",
                                    "enum": ORIGINALITY_CONCERN_ENUM,
                                },
                            },
                        },
                        "required": [
                            "image_id", "depicts_claim_object",
                            "visible_parts", "visible_issues",
                            "quality_flags", "originality_concerns",
                        ],
                    },
                },
                "aggregate": {
                    "type": "object",
                    "properties": {
                        "evidence_components_present": {
                            "type": "array",
                            "items": {"type": "string"},
                        },
                        "evidence_components_missing": {
                            "type": "array",
                            "items": {"type": "string"},
                        },
                        "overall_quality_ok": {"type": "boolean"},
                        "wrong_object_detected": {"type": "boolean"},
                        "notes": {"type": "string"},
                    },
                    "required": [
                        "evidence_components_present",
                        "evidence_components_missing",
                        "overall_quality_ok",
                        "wrong_object_detected",
                    ],
                },
            },
            "required": ["per_image", "aggregate"],
        },
    }


CLAIM_PARSE_TOOL = {
    "name": "submit_claim_parse",
    "description": "Submit structured extraction from a customer claim description.",
    "input_schema": {
        "type": "object",
        "properties": {
            "asserted_issue_type": {"type": "string", "enum": ISSUE_ENUM},
            "asserted_object_part": {"type": "string"},
            "asserts_no_damage": {"type": "boolean"},
            "severity_hint": {"type": "string", "enum": SEVERITY_ENUM},
        },
        "required": [
            "asserted_issue_type", "asserted_object_part",
            "asserts_no_damage", "severity_hint",
        ],
    },
}
