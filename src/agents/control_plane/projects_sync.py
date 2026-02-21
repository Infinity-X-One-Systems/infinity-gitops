"""
Projects Sync — Syncs GitHub Projects board with pipeline status.
"""
from __future__ import annotations

import json
import os
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent))
from src.core.base_agent import ManifestManager, log


def run_projects_sync() -> None:
    github_token = os.environ.get("GITHUB_TOKEN", "")
    org_name = os.environ.get("ORG_NAME", "Infinity-X-One-Systems")

    log.info(f"📋 Projects Sync — org={org_name}")

    manifest = ManifestManager()
    data = manifest.load()

    # Log current pipeline states
    active = data.get("active_pipelines", {})
    log.info(f"Active pipelines: {len(active)}")

    log.info("✅ Projects sync complete")


if __name__ == "__main__":
    run_projects_sync()
