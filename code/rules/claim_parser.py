from __future__ import annotations

import re
from models.enums import IssueType, Severity, ClaimObject, PARTS_BY_OBJECT
from models.schemas import ClaimParse

ISSUE_KEYWORDS: dict[IssueType, list[str]] = {
    IssueType.dent: ["dent", "ding", "dented"],
    IssueType.scratch: ["scratch", "scuff", "scrape", "scratched"],
    IssueType.crack: ["crack", "fracture", "cracked"],
    IssueType.glass_shatter: ["shatter", "shattered", "broken glass", "smashed glass"],
    IssueType.broken_part: ["broken", "snapped", "fractured", "broke"],
    IssueType.missing_part: ["missing", "lost", "gone", "removed"],
    IssueType.torn_packaging: ["torn", "ripped", "tear", "rip"],
    IssueType.crushed_packaging: ["crushed", "smashed", "flattened", "collapsed"],
    IssueType.water_damage: ["water", "wet", "soaked", "leak", "flood", "moisture"],
    IssueType.stain: ["stain", "stained", "spill", "discolor"],
}

PART_KEYWORDS: dict[str, dict[str, list[str]]] = {
    "car": {
        "front_bumper": ["front bumper", "front fender bumper", "bumper front"],
        "rear_bumper": ["rear bumper", "back bumper", "bumper rear", "bumper back"],
        "door": ["door", "driver door", "passenger door", "driver side door"],
        "hood": ["hood", "bonnet"],
        "windshield": ["windshield", "windscreen", "front glass"],
        "side_mirror": ["mirror", "side mirror", "wing mirror"],
        "headlight": ["headlight", "head light", "head lamp"],
        "taillight": ["taillight", "tail light", "tail lamp", "rear light"],
        "fender": ["fender"],
        "quarter_panel": ["quarter panel", "rear panel"],
        "body": ["body", "side panel", "side"],
    },
    "laptop": {
        "screen": ["screen", "display", "lcd", "panel", "monitor"],
        "keyboard": ["keyboard", "keys", "key board"],
        "trackpad": ["trackpad", "touchpad", "track pad"],
        "hinge": ["hinge"],
        "lid": ["lid", "top", "cover", "top cover"],
        "corner": ["corner"],
        "port": ["port", "usb", "hdmi", "jack", "slot"],
        "base": ["base", "bottom"],
        "body": ["body", "casing", "chassis", "shell"],
    },
    "package": {
        "box": ["box", "carton", "packaging"],
        "package_corner": ["corner", "edge"],
        "package_side": ["side"],
        "seal": ["seal", "tape", "sealed"],
        "label": ["label", "shipping label", "address label"],
        "contents": ["contents", "inside", "items inside"],
        "item": ["item", "product", "device", "object"],
    },
}

NEG_DAMAGE_RE = re.compile(
    r"\b(no damage|undamaged|not damaged|nothing wrong|fine|intact|all good|no dent|no scratch|no crack|no issues?)\b",
    re.I,
)

SEV_HINTS: dict[Severity, list[str]] = {
    Severity.high: ["totaled", "totalled", "destroyed", "shattered", "severe", "major", "completely"],
    Severity.medium: ["significant", "noticeable", "moderate", "big", "large"],
    Severity.low: ["small", "minor", "tiny", "slight", "light", "little"],
}


def parse_claim(text: str, claim_object: ClaimObject) -> ClaimParse:
    if not text:
        return ClaimParse()
    t = text.lower()

    # Detect issue type
    issue = IssueType.unknown
    for it, kws in ISSUE_KEYWORDS.items():
        if any(k in t for k in kws):
            issue = it
            break

    # Detect part
    part_map = PART_KEYWORDS.get(claim_object.value, {})
    part = "unknown"
    for canon, kws in part_map.items():
        if any(k in t for k in kws):
            part = canon
            break

    # Validate part is in the enum for this object
    valid_parts = PARTS_BY_OBJECT[claim_object]
    if part not in valid_parts:
        part = "unknown"

    asserts_no_damage = bool(NEG_DAMAGE_RE.search(t))
    if asserts_no_damage and issue == IssueType.unknown:
        issue = IssueType.none

    sev = Severity.unknown
    for s, kws in SEV_HINTS.items():
        if any(k in t for k in kws):
            sev = s
            break

    return ClaimParse(
        asserted_issue_type=issue,
        asserted_object_part=part,
        asserts_no_damage=asserts_no_damage,
        severity_hint=sev,
        raw_quote=text[:200],
    )
