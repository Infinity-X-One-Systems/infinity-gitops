"""
Health Monitor — 24/7 system health monitoring agent.
"""
from __future__ import annotations

import json
import os
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent))
from src.core.base_agent import ManifestManager, GitHubClient, log


def run_health_monitor() -> None:
    github_token = os.environ.get("GITHUB_TOKEN", "")
    org_name = os.environ.get("ORG_NAME", "Infinity-X-One-Systems")
    check_type = os.environ.get("CHECK_TYPE", "full")

    log.info(f"💓 Health Monitor — check_type={check_type}")

    health_status = "healthy"
    alerts = []

    # 1. Check recent workflow runs
    if check_type in ("full", "pipelines"):
        workflow_alerts = _check_workflows(github_token, org_name)
        alerts.extend(workflow_alerts)
        if any(a.get("severity") == "critical" for a in workflow_alerts):
            health_status = "degraded"

    # 2. Check open issues for stuck pipelines
    stuck_issues = _check_stuck_pipelines(github_token, org_name)
    alerts.extend(stuck_issues)

    # 3. Update manifest
    manifest = ManifestManager()
    manifest.record_heartbeat(health_status)

    # Write outputs
    gho = os.environ.get("GITHUB_OUTPUT", "")
    if gho:
        with open(gho, "a") as f:
            f.write(f"status={health_status}\n")
            f.write(f"alerts={json.dumps(alerts)[:1000]}\n")

    log.info(f"✅ Health check complete — status={health_status} alerts={len(alerts)}")

    # Step summary
    summary_file = os.environ.get("GITHUB_STEP_SUMMARY", "")
    if summary_file:
        with open(summary_file, "a") as f:
            f.write(f"# 💓 Health Monitor\n\n")
            f.write(f"**Status:** {'✅ ' if health_status == 'healthy' else '⚠️ '}{health_status}\n")
            f.write(f"**Alerts:** {len(alerts)}\n")
            f.write(f"**Check Time:** {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}\n")


def _check_workflows(token: str, org: str) -> list:
    """Check recent workflow runs for failures."""
    alerts = []
    try:
        repo = os.environ.get("GITHUB_REPOSITORY", f"{org}/infinity-gitops")
        url = f"https://api.github.com/repos/{repo}/actions/runs?per_page=20&status=failure"
        req = urllib.request.Request(
            url,
            headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"},
        )
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read())
            runs = data.get("workflow_runs", [])
            for run in runs[:5]:
                alerts.append({
                    "type": "workflow_failure",
                    "severity": "warning",
                    "message": f"Workflow failed: {run.get('name', 'unknown')}",
                    "url": run.get("html_url", ""),
                })
    except Exception as e:
        log.warning(f"Workflow check error: {e}")
    return alerts


def _check_stuck_pipelines(token: str, org: str) -> list:
    """Check for issues stuck in a pending state > 2 hours."""
    return []  # Placeholder — would check issues with old timestamps


if __name__ == "__main__":
    run_health_monitor()
