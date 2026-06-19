from __future__ import annotations

from pathlib import Path

import pandas as pd

from models.enums import ClaimObject
from models.schemas import PreflightResult
from vision.image_utils import preflight_image
from rules.history_risk import compute_history_risk
from rules.evidence_gate import infer_issue_family_from_claim, lookup_required_components


def _resolve_image_path(path_str: str, image_root: Path) -> Path:
    """Try multiple resolution strategies for a relative image path."""
    p = Path(path_str.strip())
    if p.is_absolute() and p.exists():
        return p
    candidates = [
        p,
        image_root / p.name,
        image_root / p,
        Path("dataset") / p,
        Path(".") / p,
    ]
    for c in candidates:
        if c.exists():
            return c
    # Return best guess even if it doesn't exist
    return image_root / p.name


def run_preflight(
    image_root: Path,
    image_paths_field: str,
    user_id: str,
    user_claim: str,
    claim_object: ClaimObject,
    history_df: pd.DataFrame,
    requirements_df: pd.DataFrame,
) -> PreflightResult:
    rel_paths = [p.strip() for p in image_paths_field.split(";") if p.strip()]
    per_image = []
    for rel in rel_paths:
        full = _resolve_image_path(rel, image_root)
        per_image.append(preflight_image(full))

    # History risk
    hist = history_df[history_df["user_id"] == user_id]
    tier, hist_flags = compute_history_risk(
        hist.iloc[0] if not hist.empty else None
    )

    # Required evidence components
    family = infer_issue_family_from_claim(user_claim, claim_object)
    required = lookup_required_components(requirements_df, claim_object, family)

    has_usable = any(
        not p.blurry and not p.low_light and p.resolution_ok
        for p in per_image
    )

    return PreflightResult(
        per_image=per_image,
        history_risk_tier=tier,
        history_flags=hist_flags,
        required_components=required,
        inferred_issue_family=family,
        has_any_usable_image=has_usable,
    )
