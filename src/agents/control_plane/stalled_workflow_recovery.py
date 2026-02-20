"""
Stalled Workflow Recovery — Detects and recovers stalled workflows.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent))
from src.core.base_agent import log


def run_stalled_recovery() -> None:
    github_token = os.environ.get("GITHUB_TOKEN", "")
    alerts_raw = os.environ.get("ALERTS", "[]")

    try:
        alerts = json.loads(alerts_raw)
    except json.JSONDecodeError:
        alerts = []

    log.info(f"🔄 Stalled Workflow Recovery — {len(alerts)} alerts")

    for alert in alerts:
        if alert.get("type") == "workflow_failure":
            log.warning(f"Detected failure: {alert.get('message', 'unknown')}")
            # In production: auto-restart the stalled workflow

    log.info("✅ Recovery check complete")


if __name__ == "__main__":
    run_stalled_recovery()
