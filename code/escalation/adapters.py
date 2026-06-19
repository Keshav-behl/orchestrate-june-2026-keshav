"""
Pluggable notification adapters. All are no-ops unless configured via env vars.
This is intentional — the system runs safely in eval mode without sending anything.
"""
from __future__ import annotations

import json
import os
import smtplib
from email.mime.text import MIMEText
from typing import Optional
import urllib.request


def notify_escalation(claim_id: str, reasons: list[str], output_row: dict) -> None:
    """Dispatch to all configured notifiers."""
    slack_url = os.environ.get("SLACK_WEBHOOK_URL")
    smtp_host = os.environ.get("SMTP_HOST")
    webhook_url = os.environ.get("ESCALATION_WEBHOOK_URL")

    if slack_url:
        _slack_notify(slack_url, claim_id, reasons)
    if smtp_host:
        _email_notify(smtp_host, claim_id, reasons, output_row)
    if webhook_url:
        _webhook_notify(webhook_url, claim_id, reasons, output_row)


def _slack_notify(webhook_url: str, claim_id: str, reasons: list[str]) -> None:
    payload = {
        "text": (
            f":warning: Claim `{claim_id}` escalated for human review.\n"
            f"Reasons: {', '.join(reasons)}"
        )
    }
    data = json.dumps(payload).encode()
    req = urllib.request.Request(
        webhook_url, data=data, headers={"Content-Type": "application/json"}
    )
    try:
        urllib.request.urlopen(req, timeout=5)
    except Exception:
        pass


def _email_notify(
    smtp_host: str, claim_id: str, reasons: list[str], output_row: dict
) -> None:
    smtp_port = int(os.environ.get("SMTP_PORT", "587"))
    smtp_user = os.environ.get("SMTP_USER", "")
    smtp_pass = os.environ.get("SMTP_PASS", "")
    to_addr = os.environ.get("ESCALATION_EMAIL_TO", "")
    if not to_addr:
        return
    msg = MIMEText(
        f"Claim {claim_id} requires human review.\n"
        f"Reasons: {', '.join(reasons)}\n\n"
        f"Details:\n{json.dumps(output_row, indent=2)}"
    )
    msg["Subject"] = f"[Claim Escalation] {claim_id}"
    msg["From"] = smtp_user
    msg["To"] = to_addr
    try:
        with smtplib.SMTP(smtp_host, smtp_port) as s:
            s.starttls()
            if smtp_user and smtp_pass:
                s.login(smtp_user, smtp_pass)
            s.sendmail(smtp_user, [to_addr], msg.as_string())
    except Exception:
        pass


def _webhook_notify(
    webhook_url: str, claim_id: str, reasons: list[str], output_row: dict
) -> None:
    payload = {
        "claim_id": claim_id,
        "reasons": reasons,
        "output_row": output_row,
    }
    data = json.dumps(payload).encode()
    req = urllib.request.Request(
        webhook_url, data=data, headers={"Content-Type": "application/json"}
    )
    try:
        urllib.request.urlopen(req, timeout=5)
    except Exception:
        pass
