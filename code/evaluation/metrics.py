"""Evaluation metrics for the damage claim pipeline."""
from __future__ import annotations

import pandas as pd
from sklearn.metrics import f1_score, confusion_matrix

from models.enums import OUTPUT_COLUMNS

ENUM_COLS = ["claim_status", "issue_type", "object_part", "severity"]
BOOL_COLS = ["evidence_standard_met", "valid_image"]
SET_COLS = ["risk_flags", "supporting_image_ids"]


def _set(s: str) -> set[str]:
    if not isinstance(s, str) or not s or s.lower() == "none":
        return set()
    return {x.strip() for x in s.split(";") if x.strip()}


def per_field_metrics(pred: pd.DataFrame, gold: pd.DataFrame) -> dict:
    """Compute per-field accuracy, F1, and exact-row-match metrics."""
    # Merge on user_id + image_paths as join keys
    key_cols = [c for c in ["user_id", "image_paths"] if c in pred.columns and c in gold.columns]
    if not key_cols:
        key_cols = list(pred.columns[:1])

    merged = pred.merge(gold, on=key_cols, suffixes=("_p", "_g"))
    if merged.empty:
        return {"error": "No matching rows between prediction and gold", "n": 0}

    out = {}

    for col in ENUM_COLS:
        if f"{col}_p" not in merged.columns or f"{col}_g" not in merged.columns:
            continue
        p = merged[f"{col}_p"].astype(str)
        g = merged[f"{col}_g"].astype(str)
        out[f"{col}_accuracy"] = float((p == g).mean())
        try:
            out[f"{col}_macro_f1"] = float(
                f1_score(g, p, average="macro", zero_division=0)
            )
        except Exception:
            out[f"{col}_macro_f1"] = None

    for col in BOOL_COLS:
        if f"{col}_p" not in merged.columns or f"{col}_g" not in merged.columns:
            continue
        p = merged[f"{col}_p"].astype(str).str.lower().str.strip()
        g = merged[f"{col}_g"].astype(str).str.lower().str.strip()
        out[f"{col}_accuracy"] = float((p == g).mean())

    for col in SET_COLS:
        if f"{col}_p" not in merged.columns or f"{col}_g" not in merged.columns:
            continue
        f1s = []
        for a, b in zip(merged[f"{col}_p"], merged[f"{col}_g"]):
            A, B = _set(a), _set(b)
            if not A and not B:
                f1s.append(1.0)
                continue
            if not A or not B:
                f1s.append(0.0)
                continue
            inter = len(A & B)
            prec = inter / len(A)
            rec = inter / len(B)
            f1 = 2 * prec * rec / (prec + rec) if (prec + rec) else 0.0
            f1s.append(f1)
        out[f"{col}_setf1"] = sum(f1s) / len(f1s) if f1s else 0.0

    # Exact row match across all comparable columns
    cols_to_compare = []
    for c in ENUM_COLS + BOOL_COLS:
        if f"{c}_p" in merged.columns and f"{c}_g" in merged.columns:
            cols_to_compare.append(c)

    if cols_to_compare:
        match_matrix = (
            merged[[f"{c}_p" for c in cols_to_compare]].values
            == merged[[f"{c}_g" for c in cols_to_compare]].values
        ).all(axis=1)
        out["exact_row_match"] = float(match_matrix.mean())
    else:
        out["exact_row_match"] = 0.0

    out["n"] = len(merged)
    return out


def claim_status_confusion(pred: pd.DataFrame, gold: pd.DataFrame) -> str:
    """Return a formatted confusion matrix string for claim_status."""
    key_cols = [c for c in ["user_id", "image_paths"] if c in pred.columns and c in gold.columns]
    merged = pred.merge(gold, on=key_cols, suffixes=("_p", "_g"))
    if merged.empty or "claim_status_p" not in merged.columns:
        return "No confusion matrix available."

    labels = ["supported", "contradicted", "not_enough_information"]
    p_vals = merged["claim_status_p"].astype(str)
    g_vals = merged["claim_status_g"].astype(str)

    try:
        cm = confusion_matrix(g_vals, p_vals, labels=labels)
        header = "True\\Pred   | " + " | ".join(f"{l[:8]:>8}" for l in labels)
        lines = [header, "-" * len(header)]
        for i, lab in enumerate(labels):
            row = f"{lab[:12]:12s} | " + " | ".join(f"{cm[i][j]:8d}" for j in range(len(labels)))
            lines.append(row)
        return "\n".join(lines)
    except Exception as e:
        return f"Confusion matrix error: {e}"
