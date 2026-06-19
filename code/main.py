"""
CSV mode entry point.
Usage: python main.py --input dataset/claims.csv --output output.csv --image-root dataset/images/sample
"""
from __future__ import annotations

import argparse
import asyncio
import csv
import sys
import time
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv
from rich.console import Console

# Ensure 'code' package is importable when run from repo root
sys.path.insert(0, str(Path(__file__).parent))

from models.enums import OUTPUT_COLUMNS
from pipeline.orchestrator import Orchestrator
from infra.cache import CACHE
from infra.config import CFG

console = Console()
load_dotenv()


def validate_column_order(rows: list[dict]) -> None:
    """Fail loudly if column order doesn't match OUTPUT_COLUMNS exactly."""
    if not rows:
        return
    actual = list(rows[0].keys())
    expected = OUTPUT_COLUMNS
    if actual != expected:
        raise ValueError(
            f"Column order mismatch!\n"
            f"Expected: {expected}\n"
            f"Actual:   {actual}"
        )


def main() -> None:
    ap = argparse.ArgumentParser(description="Damage claim verification pipeline")
    ap.add_argument("--input", required=True, help="Input claims CSV")
    ap.add_argument("--output", required=True, help="Output CSV path")
    ap.add_argument("--image-root", required=True, help="Root dir for image paths")
    ap.add_argument("--history", default="dataset/user_history.csv")
    ap.add_argument("--requirements", default="dataset/evidence_requirements.csv")
    ap.add_argument("--concurrency", type=int, default=CFG.max_concurrency)
    ap.add_argument("--limit", type=int, default=None, help="Process only N rows (debug)")
    ap.add_argument("--no-cache", action="store_true", help="Disable cache reads")
    args = ap.parse_args()

    CFG.max_concurrency = args.concurrency

    claims = pd.read_csv(args.input)
    if args.limit:
        claims = claims.head(args.limit)

    history = pd.read_csv(args.history)
    requirements = pd.read_csv(args.requirements)

    console.print(
        f"[bold blue]Processing {len(claims)} claims[/bold blue] "
        f"from [cyan]{args.input}[/cyan]"
    )

    orch = Orchestrator(Path(args.image_root), history, requirements)

    t0 = time.time()
    results = asyncio.run(orch.run(claims))
    elapsed = time.time() - t0

    rows = [r.to_csv_dict() for r in results]

    # Reorder each dict to match OUTPUT_COLUMNS exactly
    ordered_rows = [{k: row[k] for k in OUTPUT_COLUMNS} for row in rows]

    # Programmatic column order assertion — fails loudly if wrong
    validate_column_order(ordered_rows)

    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=OUTPUT_COLUMNS)
        w.writeheader()
        w.writerows(ordered_rows)

    console.print(
        f"[green]Wrote {len(rows)} rows to {args.output} "
        f"in {elapsed:.1f}s[/green]"
    )
    console.print(f"Cache stats: {CACHE.summary()}")

    # Validate enum values
    from models.enums import (
        VALID_CLAIM_STATUSES, VALID_ISSUE_TYPES, VALID_SEVERITIES,
        VALID_CLAIM_OBJECTS, VALID_RISK_FLAGS,
    )
    errors = []
    for i, row in enumerate(ordered_rows):
        if row["claim_status"] not in VALID_CLAIM_STATUSES:
            errors.append(f"Row {i}: invalid claim_status '{row['claim_status']}'")
        if row["issue_type"] not in VALID_ISSUE_TYPES:
            errors.append(f"Row {i}: invalid issue_type '{row['issue_type']}'")
        if row["severity"] not in VALID_SEVERITIES:
            errors.append(f"Row {i}: invalid severity '{row['severity']}'")
    if errors:
        for e in errors:
            console.print(f"[red]VALIDATION ERROR: {e}[/red]")
        sys.exit(1)
    else:
        console.print("[green]All enum values validated OK[/green]")


if __name__ == "__main__":
    main()
