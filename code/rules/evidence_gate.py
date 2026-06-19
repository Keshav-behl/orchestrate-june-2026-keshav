from __future__ import annotations

import pandas as pd
from models.enums import ClaimObject


def lookup_required_components(
    requirements_df: pd.DataFrame,
    claim_object: ClaimObject,
    issue_family: str,
) -> list[str]:
    """
    Returns list of canonical component labels required for the given claim.
    Tries exact match first, then 'all' object, then returns a safe default.
    """
    df = requirements_df
    matches = df[
        (df["claim_object"].isin([claim_object.value, "all"]))
        & (df["applies_to"].str.lower() == issue_family.lower())
    ]
    if matches.empty:
        return ["wide_shot", "close_up_of_damage"]

    raw = " ; ".join(matches["minimum_image_evidence"].astype(str).tolist())
    out = set()
    text = raw.lower()

    rules = {
        "wide_shot": ["wide shot", "wide_shot", "overall", "full view", "whole"],
        "close_up_of_damage": ["close-up", "close up", "close_up", "detail"],
        "license_plate_or_vin": ["plate", "vin"],
        "damaged_panel": ["damaged panel", "panel"],
        "undamaged_reference": ["reference", "undamaged"],
        "serial_number_or_label": ["serial", "label"],
        "damaged_component": ["component", "part"],
        "powered_on_screen": ["powered", "screen on"],
        "wide_shot_of_package": ["package", "box", "wide"],
        "shipping_label": ["shipping", "label"],
        "contents_visible": ["contents", "inside"],
        "tamper_evidence": ["seal", "tamper"],
    }
    for canon, terms in rules.items():
        if any(t in text for t in terms):
            out.add(canon)

    if not out:
        out = {"wide_shot", "close_up_of_damage"}

    # Always require wide_shot as a baseline
    out.add("wide_shot")
    return sorted(out)


def infer_issue_family_from_claim(claim_text: str, claim_object: ClaimObject) -> str:
    """Deterministic keyword scan to map claim text to an issue family."""
    t = claim_text.lower()

    if any(k in t for k in ("crush", "smash", "flatten")) and claim_object == ClaimObject.package:
        return "packaging damage"
    if any(k in t for k in ("torn", "rip")) and claim_object == ClaimObject.package:
        return "packaging damage"
    if "shatter" in t or "broken glass" in t or "windshield" in t:
        return "glass damage"
    if "crack" in t:
        return "crack"
    if any(k in t for k in ("dent", "scratch", "scuff", "ding")):
        return "dent or scratch"
    if "missing" in t or "lost" in t:
        return "missing part"
    if any(k in t for k in ("broken", "snapped", "fractur")):
        return "broken part"
    if "water" in t or "wet" in t or "soaked" in t:
        return "water damage"
    if "stain" in t or "discolor" in t:
        return "stain"
    if any(k in t for k in ("no damage", "undamaged", "fine", "intact", "nothing wrong")):
        return "no damage"
    return "unknown"
