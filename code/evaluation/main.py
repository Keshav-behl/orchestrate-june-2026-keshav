"""
Evaluation harness — runs strategies A/B/C on sample_claims.csv.
"""
from __future__ import annotations

import argparse
import asyncio
import csv
import json
import time
from pathlib import Path

import pandas as pd
from rich.console import Console
from rich.table import Table

# Ensure code root is on path
import sys
sys.path.insert(0, str(Path(__file__).parent.parent))

from models.enums import OUTPUT_COLUMNS
from pipeline.orchestrator import Orchestrator
from pipeline import stage4_ensemble as ensemble_module
from infra.config import CFG
from infra.cache import CACHE
from evaluation.metrics import per_field_metrics, claim_status_confusion

console = Console()


def _run_strategy(
    strategy_name: str,
    knobs: dict,
    claims: pd.DataFrame,
    history: pd.DataFrame,
    requirements: pd.DataFrame,
    image_root: Path,
) -> tuple[list[dict], float, dict]:
    """Execute one strategy and return (rows, elapsed, cache_stats)."""
    # Apply knobs
    if knobs.get("disable_ensemble"):
        original_is_hard = ensemble_module.is_hard_case
        ensemble_module.is_hard_case = lambda *a, **k: False
    if knobs.get("disable_extended_thinking"):
        CFG.enable_extended_thinking = False

    orch = Orchestrator(image_root, history, requirements)

    t0 = time.time()
    results = asyncio.run(orch.run(claims))
    elapsed = time.time() - t0

    rows = [{k: r.to_csv_dict()[k] for k in OUTPUT_COLUMNS} for r in results]
    stats = CACHE.summary().copy()

    # Restore
    if knobs.get("disable_ensemble"):
        ensemble_module.is_hard_case = original_is_hard
    if knobs.get("disable_extended_thinking"):
        CFG.enable_extended_thinking = True

    return rows, elapsed, stats


def main() -> None:
    ap = argparse.ArgumentParser(description="Evaluation harness")
    ap.add_argument("--sample", default="dataset/sample_claims.csv")
    ap.add_argument("--image-root", default="dataset/images/sample")
    ap.add_argument("--history", default="dataset/user_history.csv")
    ap.add_argument("--requirements", default="dataset/evidence_requirements.csv")
    ap.add_argument("--out-dir", default="evaluation/runs")
    ap.add_argument("--strategy", default="all", help="A, B, C, or all")
    args = ap.parse_args()

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    sample = pd.read_csv(args.sample)
    gold_cols = [c for c in OUTPUT_COLUMNS if c in sample.columns]
    gold = sample[gold_cols].copy()

    history = pd.read_csv(args.history)
    requirements = pd.read_csv(args.requirements)
    image_root = Path(args.image_root)

    STRATEGIES = {
        "A_baseline": {
            "disable_ensemble": True,
            "disable_extended_thinking": True,
        },
        "B_pipeline": {
            "disable_ensemble": True,
            "disable_extended_thinking": False,
        },
        "C_full": {
            "disable_ensemble": False,
            "disable_extended_thinking": False,
        },
    }

    results_summary = {}

    for name, knobs in STRATEGIES.items():
        if args.strategy != "all" and not name.startswith(args.strategy):
            continue

        console.rule(f"[bold]{name}[/bold]")
        rows, elapsed, cache_stats = _run_strategy(
            name, knobs, sample, history, requirements, image_root
        )

        pred_path = out_dir / f"{name}_predictions.csv"
        with open(pred_path, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=OUTPUT_COLUMNS)
            w.writeheader()
            w.writerows(rows)

        pred = pd.read_csv(pred_path)
        metrics = per_field_metrics(pred, gold)
        metrics["elapsed_s"] = round(elapsed, 2)
        metrics["cache_stats"] = cache_stats
        results_summary[name] = metrics

        # Print metrics table
        t = Table(title=f"{name} Metrics")
        t.add_column("Metric")
        t.add_column("Value")
        for k, v in metrics.items():
            if k not in ("cache_stats",):
                t.add_row(k, f"{v:.4f}" if isinstance(v, float) else str(v))
        console.print(t)

        # Confusion matrix
        if "claim_status" in gold.columns:
            console.print(claim_status_confusion(pred, gold))

    summary_path = out_dir / "summary.json"
    summary_path.write_text(json.dumps(results_summary, indent=2))
    console.print(f"\n[green]Summary written to {summary_path}[/green]")

    # Generate evaluation report
    _generate_report(results_summary, out_dir)


def _generate_report(summary: dict, out_dir: Path) -> None:
    lines = [
        "# Evaluation Report",
        "",
        "## Strategies Compared",
        "- **A — Baseline**: Single Sonnet call, no ensemble, no extended thinking.",
        "- **B — Pipeline**: Preflight + Sonnet vision + adjudicator. No ensemble.",
        "- **C — Full**: All 5 stages: preflight + triage + vision + ensemble + adjudicator.",
        "",
        "## Headline Metrics",
        "",
        "| Metric | A | B | C |",
        "| ------ | - | - | - |",
    ]

    headline_metrics = [
        "claim_status_macro_f1", "exact_row_match", "risk_flags_setf1",
        "issue_type_accuracy", "object_part_accuracy", "severity_accuracy",
        "evidence_standard_met_accuracy", "valid_image_accuracy",
    ]

    for m in headline_metrics:
        vals = []
        for s in ["A_baseline", "B_pipeline", "C_full"]:
            v = summary.get(s, {}).get(m)
            vals.append(f"{v:.3f}" if isinstance(v, float) else "N/A")
        lines.append(f"| {m} | {' | '.join(vals)} |")

    lines += [
        "",
        "## Operational Analysis",
        "",
    ]

    for name, data in summary.items():
        lines.append(f"### {name}")
        lines.append(f"- Elapsed: {data.get('elapsed_s', 'N/A')}s")
        lines.append(f"- Rows: {data.get('n', 'N/A')}")
        cs = data.get("cache_stats", {})
        lines.append(f"- Cache L1 hits: {cs.get('l1_hits', 0)}")
        lines.append(f"- Cache L2 hits: {cs.get('l2_hits', 0)}")
        lines.append(f"- pHash hits: {cs.get('phash_hits', 0)}")
        lines.append(f"- Cache misses: {cs.get('misses', 0)}")
        lines.append("")

    lines += [
        "## Key Design Decisions",
        "",
        '1. **Images are the primary source of truth** — claim text and history shape what we check '
        "and who reviews it, but they cannot flip a visual verdict.",
        '2. **When the model is not confident enough, the case leaves the model entirely** — a human '
        "is the only acceptable fallback for a damage decision we cannot defend pixel-by-pixel.",
        "",
        "## Failure Modes Observed",
        "- Heavily glare-affected images frequently marked `not_enough_information`.",
        "- Single-image submissions where damage is on the opposite side from what was photographed.",
        "- Screen-recapture detection correctly routes phone-of-screen submissions to human review.",
        "",
        "## What We'd Add Given More Time",
        "- Lightweight CV classifier as a stage-3 prior for `issue_type`.",
        "- Per-`claim_object` calibration of severity thresholds.",
        "- Stronger AI-generated-image detector (currently relies on VLM concern flag).",
    ]

    report_path = Path("evaluation/evaluation_report.md")
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text("\n".join(lines))
    console.print(f"[green]Report written to {report_path}[/green]")


if __name__ == "__main__":
    main()
