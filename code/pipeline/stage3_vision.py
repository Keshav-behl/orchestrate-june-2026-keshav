from __future__ import annotations

from pathlib import Path

from models.enums import ClaimObject, PARTS_BY_OBJECT
from models.schemas import VisionResult, PreflightResult
from vision.client import call_with_images
from vision.tools import build_vision_tool
from vision.prompts import VISION_SYSTEM, VISION_USER_TEMPLATE, FEW_SHOT_NOTES
from infra.config import CFG


async def run_vision(
    claim_object: ClaimObject,
    user_claim: str,
    image_paths: list[Path],
    preflight: PreflightResult,
    *,
    system_override: str | None = None,
    shuffle: bool = False,
    cache_label: str = "primary",
) -> VisionResult:
    parts = sorted(PARTS_BY_OBJECT[claim_object])
    tool = build_vision_tool(parts)

    valid_paths = [p for p in image_paths if p.exists()]
    sha_list = [
        pre.sha256 for pre, p in zip(preflight.per_image, image_paths)
        if p.exists()
    ]

    if not valid_paths:
        # No valid images — return minimal result
        return VisionResult(
            per_image=[],
            aggregate=__import__("models.schemas", fromlist=["AggregateVisionResult"]).AggregateVisionResult(
                evidence_components_present=[],
                evidence_components_missing=["wide_shot", "close_up_of_damage"],
                overall_quality_ok=False,
                wrong_object_detected=False,
                notes="No valid image files found",
            ),
        )

    user_text = VISION_USER_TEMPLATE.format(
        claim_object=claim_object.value,
        user_claim=user_claim,
        parts=", ".join(parts),
    ) + "\n\n" + FEW_SHOT_NOTES

    extended = CFG.enable_extended_thinking and (
        claim_object == ClaimObject.car
        or any(
            "non_original_image" in p.flags or "possible_manipulation" in p.flags
            for p in preflight.per_image
        )
        or any(
            k in user_claim.lower()
            for k in ("totaled", "shattered", "destroyed")
        )
    )

    parsed = await call_with_images(
        op=f"vision_{cache_label}",
        model=CFG.vision_model,
        image_paths=valid_paths,
        image_sha256s=sha_list,
        system=system_override or VISION_SYSTEM,
        user_text=user_text,
        tool=tool,
        extended_thinking=extended,
        max_image_long_edge=CFG.max_image_long_edge,
        shuffle_images=shuffle,
        cache_extra={"shuffle": shuffle, "label": cache_label},
    )
    return VisionResult.model_validate(parsed)
