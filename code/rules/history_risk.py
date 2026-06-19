from __future__ import annotations

import pandas as pd
from typing import Tuple


def compute_history_risk(
    history_row: pd.Series | None,
) -> Tuple[str, list[str]]:
    """
    Returns (tier ∈ {low, medium, high}, contributing_flags).
    THIS FUNCTION NEVER RETURNS A CLAIM STATUS — only a tier and flags.
    History can raise a risk tier and route to human review, but it
    CANNOT flip a visual verdict.
    """
    if history_row is None or (hasattr(history_row, "__len__") and len(history_row) == 0):
        return "low", []

    flags = []
    score = 0

    past = float(history_row.get("past_claim_count", 0) or 0)
    rejected = float(history_row.get("rejected_claim", 0) or 0)
    last90 = float(history_row.get("last_90_days_claim_count", 0) or 0)
    accepted = float(history_row.get("accept_claim", 0) or 0)
    history_flags = str(history_row.get("history_flags", "") or "")

    reject_rate = rejected / past if past > 0 else 0
    if reject_rate > 0.4:
        score += 2
        flags.append("high_rejection_rate")
    if last90 >= 4:
        score += 2
        flags.append("frequency_spike_90d")
    elif last90 >= 2:
        score += 1
    if past >= 8 and accepted == 0:
        score += 2
        flags.append("never_accepted")

    bad_terms = ("fraud", "manipulat", "duplicate", "stock", "previous", "watchlist")
    if any(t in history_flags.lower() for t in bad_terms):
        score += 2
        flags.append("history_flag_present")

    if score >= 4:
        return "high", flags
    if score >= 2:
        return "medium", flags
    return "low", flags
