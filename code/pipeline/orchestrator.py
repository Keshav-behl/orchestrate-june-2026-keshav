"""
5-stage orchestrator. Shared by CSV mode (main.py) and HTTP mode (server.py).
"""
from __future__ import annotations

import asyncio
import time
from pathlib import Path
from typing import Callable, Optional

import pandas as pd
from rich.console import Console
from tqdm.asyncio import tqdm_asyncio

from models.enums import ClaimObject, OUTPUT_COLUMNS
from models.schemas import OutputRow
from rules.claim_parser import parse_claim
from rules.adjudication import adjudicate
from .stage1_preflight import run_preflight
from .stage2_triage import run_triage
from .stage3_vision import run_vision
from .stage4_ensemble import is_hard_case, run_ensemble
from .escalation import should_escalate
from escalation.queue import EscalationQueue
from infra.config import CFG
from infra.logging import get_logger

console = Console()
logger = get_logger("orchestrator")


class Orchestrator:
    def __init__(
        self,
        image_root: Path,
        history_df: pd.DataFrame,
        requirements_df: pd.DataFrame,
        escalation_queue: Optional[EscalationQueue] = None,
        progress_callback: Optional[Callable] = None,
    ):
        self.image_root = image_root
        self.history_df = history_df
        self.requirements_df = requirements_df
        self.escalation_queue = escalation_queue or EscalationQueue()
        self.progress_callback = progress_callback
        self.sem = asyncio.Semaphore(CFG.max_concurrency)

    def _resolve_images(self, paths_field: str) -> list[Path]:
        out = []
        for p_str in paths_field.split(";"):
            p_str = p_str.strip()
            if not p_str:
                continue
            p = Path(p_str)
            if p.is_absolute() and p.exists():
                out.append(p)
                continue
            candidates = [
                p,
                self.image_root / p.name,
                self.image_root / p,
                Path("dataset") / p,
                Path(".") / p,
            ]
            resolved = next((c for c in candidates if c.exists()), self.image_root / p.name)
            out.append(resolved)
        return out

    async def _emit(self, claim_id: str, stage: str, status: str, details: dict = None):
        if self.progress_callback:
            await self.progress_callback({
                "claim_id": claim_id,
                "stage": stage,
                "status": status,
                "details": details or {},
            })

    async def process_row(
        self,
        row: pd.Series,
        claim_id: Optional[str] = None,
    ) -> OutputRow:
        async with self.sem:
            user_id = str(row["user_id"])
            paths_field = str(row["image_paths"])
            user_claim = str(row["user_claim"])
            claim_object = ClaimObject(str(row["claim_object"]).strip().lower())
            cid = claim_id or user_id

            image_paths = self._resolve_images(paths_field)

            await self._emit(cid, "preflight", "running")
            preflight = run_preflight(
                self.image_root, paths_field, user_id, user_claim,
                claim_object, self.history_df, self.requirements_df,
            )
            claim = parse_claim(user_claim, claim_object)
            await self._emit(cid, "preflight", "done", {
                "flags": list({f for p in preflight.per_image for f in p.flags}),
                "history_tier": preflight.history_risk_tier,
            })

            triage = None
            vision = None
            ensemble_disagreement = False

            try:
                await self._emit(cid, "triage", "running")
                triage = await run_triage(claim_object, user_claim, image_paths, preflight)
                await self._emit(cid, "triage", "done", {
                    "early_exit": triage.early_exit,
                    "object_visible": triage.object_visible,
                })

                if not triage.early_exit:
                    await self._emit(cid, "vision", "running")
                    primary = await run_vision(
                        claim_object, user_claim, image_paths, preflight,
                        cache_label="primary",
                    )
                    await self._emit(cid, "vision", "done")

                    await self._emit(cid, "ensemble", "checking")
                    if is_hard_case(primary, claim):
                        await self._emit(cid, "ensemble", "running")
                        vision, ensemble_disagreement = await run_ensemble(
                            claim_object, user_claim, image_paths, preflight, primary,
                        )
                        await self._emit(cid, "ensemble", "done", {
                            "disagreement": ensemble_disagreement,
                        })
                    else:
                        vision = primary
                        await self._emit(cid, "ensemble", "skipped")

            except Exception as e:
                logger.error(f"Row {user_id} VLM error: {e}")
                await self._emit(cid, "vision", "error", {"error": str(e)})

            await self._emit(cid, "adjudication", "running")
            output = adjudicate(
                user_id=user_id,
                image_paths=paths_field,
                user_claim=user_claim,
                claim_object=claim_object,
                preflight=preflight,
                claim=claim,
                triage=triage,
                vision=vision,
                ensemble_disagreement=ensemble_disagreement,
            )

            # Escalation check
            should_esc, esc_reasons = should_escalate(
                preflight=preflight,
                triage=triage,
                vision=vision,
                claim=claim,
                ensemble_disagreement=ensemble_disagreement,
                claim_object=claim_object,
                output_row=output,
            )
            if should_esc:
                await self.escalation_queue.enqueue(
                    claim_id=cid,
                    user_id=user_id,
                    reasons=esc_reasons,
                    image_sha256s=[p.sha256 for p in preflight.per_image],
                    flags=list({f for p in preflight.per_image for f in p.flags}),
                    claim_parse=claim.model_dump(),
                    vision_response=vision.model_dump() if vision else None,
                    output_row=output.model_dump(),
                )

            await self._emit(cid, "adjudication", "done", {
                "claim_status": output.claim_status.value,
                "escalated": should_esc,
            })

            return output

    async def run(self, claims_df: pd.DataFrame) -> list[OutputRow]:
        coros = [self.process_row(row) for _, row in claims_df.iterrows()]
        return await tqdm_asyncio.gather(*coros, desc="Processing claims")
