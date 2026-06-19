"""
FastAPI server — HTTP entry point for the customer-facing UI.
Same orchestrator code path as main.py; only the I/O differs.
"""
from __future__ import annotations

import asyncio
import json
import os
import shutil
import sys
import time
import uuid
from pathlib import Path
from typing import Optional

import pandas as pd
from dotenv import load_dotenv
from fastapi import (
    FastAPI, File, Form, Header, HTTPException, UploadFile, WebSocket,
    WebSocketDisconnect,
)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

sys.path.insert(0, str(Path(__file__).parent))

load_dotenv()

from models.enums import OUTPUT_COLUMNS
from pipeline.orchestrator import Orchestrator
from pipeline.stage1_preflight import run_preflight
from vision.image_utils import preflight_image
from escalation.queue import EscalationQueue
from infra.cache import CACHE
from infra.config import CFG

app = FastAPI(title="Damage Claim Verification API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

UPLOADS_DIR = Path("uploads")
UPLOADS_DIR.mkdir(exist_ok=True)
HISTORY_DF = pd.read_csv("dataset/user_history.csv")
REQUIREMENTS_DF = pd.read_csv("dataset/evidence_requirements.csv")
ESC_QUEUE = EscalationQueue()

# In-memory claim state storage
claim_store: dict[str, dict] = {}

# WebSocket connections per claim_id
ws_connections: dict[str, list[WebSocket]] = {}

REVIEWER_TOKEN = os.environ.get("REVIEWER_TOKEN", "dev-reviewer-token")


def _check_reviewer(x_reviewer_token: Optional[str] = Header(default=None)) -> None:
    if x_reviewer_token != REVIEWER_TOKEN:
        raise HTTPException(status_code=403, detail="Invalid reviewer token")


# ---- Static files ----
FRONTEND_DIST = Path(__file__).parent.parent / "frontend" / "dist"
if FRONTEND_DIST.exists():
    app.mount("/app", StaticFiles(directory=str(FRONTEND_DIST), html=True), name="frontend")


# ---- POST /api/claims ----
@app.post("/api/claims")
async def submit_claim(
    claim_object: str = Form(...),
    user_claim: str = Form(...),
    user_id: Optional[str] = Form(default=None),
    images: list[UploadFile] = File(...),
):
    claim_id = str(uuid.uuid4())[:8]
    uid = user_id or f"anon_{claim_id}"

    claim_dir = UPLOADS_DIR / claim_id
    claim_dir.mkdir(parents=True, exist_ok=True)

    saved_paths = []
    for img in images:
        dest = claim_dir / img.filename
        with open(dest, "wb") as f:
            shutil.copyfileobj(img.file, f)
        saved_paths.append(str(dest))

    image_paths_field = ";".join(saved_paths)

    claim_store[claim_id] = {
        "claim_id": claim_id,
        "user_id": uid,
        "user_claim": user_claim,
        "claim_object": claim_object,
        "image_paths": image_paths_field,
        "status": "processing",
        "created_at": time.time(),
        "output_row": None,
        "stage_events": [],
    }

    # Kick off pipeline in background
    asyncio.create_task(_run_pipeline(claim_id, uid, image_paths_field, user_claim, claim_object))

    return JSONResponse({
        "claim_id": claim_id,
        "status": "processing",
        "message": "Claim received. Processing will begin shortly.",
    })


async def _broadcast(claim_id: str, event: dict) -> None:
    """Push event to all subscribed WebSocket clients."""
    claim_store.get(claim_id, {}).get("stage_events", []).append(event)
    for ws in ws_connections.get(claim_id, []):
        try:
            await ws.send_json(event)
        except Exception:
            pass


async def _run_pipeline(
    claim_id: str, user_id: str, image_paths_field: str,
    user_claim: str, claim_object: str,
) -> None:
    async def progress_callback(event: dict) -> None:
        await _broadcast(claim_id, event)

    orch = Orchestrator(
        image_root=UPLOADS_DIR / claim_id,
        history_df=HISTORY_DF,
        requirements_df=REQUIREMENTS_DF,
        escalation_queue=ESC_QUEUE,
        progress_callback=progress_callback,
    )

    row = pd.Series({
        "user_id": user_id,
        "image_paths": image_paths_field,
        "user_claim": user_claim,
        "claim_object": claim_object,
    })

    try:
        result = await orch.process_row(row, claim_id=claim_id)
        claim_store[claim_id]["output_row"] = result.to_csv_dict()
        claim_store[claim_id]["status"] = "completed"
        await _broadcast(claim_id, {
            "claim_id": claim_id,
            "stage": "complete",
            "status": "done",
            "result": result.to_csv_dict(),
        })
    except Exception as e:
        claim_store[claim_id]["status"] = "error"
        claim_store[claim_id]["error"] = str(e)
        await _broadcast(claim_id, {
            "claim_id": claim_id,
            "stage": "error",
            "status": "error",
            "details": {"error": str(e)},
        })


# ---- GET /api/claims/{id} ----
@app.get("/api/claims/{claim_id}")
async def get_claim(claim_id: str):
    claim = claim_store.get(claim_id)
    if not claim:
        raise HTTPException(status_code=404, detail="Claim not found")
    return JSONResponse(claim)


# ---- WS /api/claims/{id}/stream ----
@app.websocket("/api/claims/{claim_id}/stream")
async def claim_stream(websocket: WebSocket, claim_id: str):
    await websocket.accept()
    ws_connections.setdefault(claim_id, []).append(websocket)
    try:
        # Send backlog of events
        claim = claim_store.get(claim_id, {})
        for event in claim.get("stage_events", []):
            await websocket.send_json(event)
        if claim.get("status") in ("completed", "error"):
            await websocket.send_json({
                "claim_id": claim_id,
                "stage": "complete",
                "status": claim["status"],
                "result": claim.get("output_row"),
            })
            return
        # Wait for more events
        while True:
            await asyncio.sleep(1)
            if claim_store.get(claim_id, {}).get("status") in ("completed", "error"):
                break
    except WebSocketDisconnect:
        pass
    finally:
        ws_connections.get(claim_id, []).remove(websocket)


# ---- POST /api/preflight/preview ----
@app.post("/api/preflight/preview")
async def preflight_preview(image: UploadFile = File(...)):
    tmp_path = UPLOADS_DIR / f"tmp_{uuid.uuid4().hex[:8]}_{image.filename}"
    with open(tmp_path, "wb") as f:
        shutil.copyfileobj(image.file, f)
    try:
        result = preflight_image(tmp_path)
        return JSONResponse(result.model_dump())
    finally:
        tmp_path.unlink(missing_ok=True)


# ---- GET /api/review/queue ----
@app.get("/api/review/queue")
async def review_queue(
    x_reviewer_token: Optional[str] = Header(default=None),
    limit: int = 50,
):
    _check_reviewer(x_reviewer_token)
    return JSONResponse(ESC_QUEUE.get_queue(limit=limit))


# ---- POST /api/review/{id}/decision ----
@app.post("/api/review/{claim_id}/decision")
async def review_decision(
    claim_id: str,
    x_reviewer_token: Optional[str] = Header(default=None),
    decision: str = Form(...),
    notes: str = Form(default=""),
):
    _check_reviewer(x_reviewer_token)
    ok = ESC_QUEUE.resolve(claim_id, decision, notes)
    if not ok:
        raise HTTPException(status_code=404, detail="Claim not found or already resolved")
    return JSONResponse({"status": "resolved", "claim_id": claim_id, "decision": decision})


# ---- GET /api/stats ----
@app.get("/api/stats")
async def get_stats():
    total = len(claim_store)
    status_counts = {}
    for c in claim_store.values():
        s = c.get("status", "unknown")
        status_counts[s] = status_counts.get(s, 0) + 1

    result_counts: dict[str, int] = {}
    risk_flag_counts: dict[str, int] = {}
    for c in claim_store.values():
        row = c.get("output_row")
        if row:
            cs = row.get("claim_status", "unknown")
            result_counts[cs] = result_counts.get(cs, 0) + 1
            for flag in (row.get("risk_flags") or "none").split(";"):
                flag = flag.strip()
                if flag and flag != "none":
                    risk_flag_counts[flag] = risk_flag_counts.get(flag, 0) + 1

    return JSONResponse({
        "total_claims": total,
        "status_breakdown": status_counts,
        "verdict_breakdown": result_counts,
        "escalation_stats": ESC_QUEUE.stats(),
        "cache_stats": CACHE.summary(),
        "top_risk_flags": sorted(
            risk_flag_counts.items(), key=lambda x: -x[1]
        )[:10],
    })


@app.get("/health")
async def health():
    return {"status": "ok"}
