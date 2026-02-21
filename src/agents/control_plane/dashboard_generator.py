"""
Dashboard Generator — Generates data for GitHub Pages TAP Protocol UI.
"""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent))
from src.core.base_agent import ManifestManager, log

DOCS_DIR = Path("docs")


def run_dashboard_generator() -> None:
    github_token = os.environ.get("GITHUB_TOKEN", "")
    org_name = os.environ.get("ORG_NAME", "Infinity-X-One-Systems")

    DOCS_DIR.mkdir(exist_ok=True)

    log.info("📊 Dashboard Generator — refreshing Pages data")

    manifest = ManifestManager()
    data = manifest.load()

    # Generate dashboard data JSON for the Pages UI to consume
    dashboard_data = {
        "system": data.get("system", "Infinity Invention Machine"),
        "version": data.get("version", "2.0.0"),
        "health": data.get("system_health", {}),
        "metrics": data.get("metrics", {}),
        "cloudflare": data.get("cloudflare", {}),
        "tap_protocol": data.get("tap_protocol", {}),
        "benchmark_target": data.get("benchmark_target", 110),
        "last_updated": datetime.now(timezone.utc).isoformat(),
        "active_pipelines_count": len(data.get("active_pipelines", {})),
    }

    with open(DOCS_DIR / "dashboard-data.json", "w") as f:
        json.dump(dashboard_data, f, indent=2)

    log.info("✅ Dashboard data refreshed")


if __name__ == "__main__":
    run_dashboard_generator()
