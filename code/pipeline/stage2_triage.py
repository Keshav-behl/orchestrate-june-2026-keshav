from __future__ import annotations

from pathlib import Path

from models.schemas import TriageResult, PreflightResult
from models.enums import ClaimObject
from vision.client import call_with_images
from vision.tools import TRIAGE_TOOL
from vision.prompts import TRIAGE_SYSTEM
from infra.config import CFG

TRIAGE_USER_TEMPLATE = (
    "Claim object: {claim_object}\n"
    "User claim: \"\"\"{user_claim}\"\"\"\n\n"
    "Inspect the {n} thumbnail image(s) and call submit_triage with your analysis."
)


async def run_triage(
    claim_object: ClaimObject,
    user_claim: str,
    image_paths: list[Path],
    preflight: PreflightResult,
) -> TriageResult:
    # Only use images that actually exist
    valid_paths = [p for p in image_paths if p.exists()]
    valid_sha = [pre.sha256 for pre, p in zip(preflight.per_image, image_paths) if p.exists()]

    if not valid_paths:
        return TriageResult(
            object_visible="unclear",
            object_match_claim=False,
            any_damage_visible=False,
            image_quality_ok=False,
            confidence="low",
            early_exit=True,
            early_exit_reason="image_quality_ok=false on all (no valid images)",
        )

    parsed = await call_with_images(
        op="triage",
        model=CFG.triage_model,
        image_paths=valid_paths,
        image_sha256s=valid_sha,
        system=TRIAGE_SYSTEM,
        user_text=TRIAGE_USER_TEMPLATE.format(
            claim_object=claim_object.value,
            user_claim=user_claim,
            n=len(valid_paths),
        ),
        tool=TRIAGE_TOOL,
        max_image_long_edge=CFG.thumb_long_edge,
        extended_thinking=False,
    )

    res = TriageResult.model_validate(parsed)

    # Early-exit decision
    if not res.object_match_claim and res.confidence == "high":
        res.early_exit = True
        res.early_exit_reason = "wrong_object high-confidence"
    elif not res.image_quality_ok and all(
        p.blurry or p.low_light or not p.resolution_ok
        for p in preflight.per_image
    ):
        res.early_exit = True
        res.early_exit_reason = "image_quality_ok=false on all"

    return res
