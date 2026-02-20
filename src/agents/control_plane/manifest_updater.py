"""
Manifest Updater — Updates genesis_manifest.json with latest system state.
"""
from __future__ import annotations

import os
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent))
from src.core.base_agent import ManifestManager, log


def run_manifest_updater() -> None:
    health_status = os.environ.get("HEALTH_STATUS", "healthy")
    tunnel_healthy = os.environ.get("TUNNEL_HEALTHY", "true") == "true"
    gateway_healthy = os.environ.get("GATEWAY_HEALTHY", "true") == "true"

    manifest = ManifestManager()
    data = manifest.load()

    data["system_health"]["overall_status"] = health_status
    data["system_health"]["last_health_check"] = datetime.now(timezone.utc).isoformat()
    data["cloudflare"]["tunnel_healthy"] = tunnel_healthy
    data["cloudflare"]["gateway_healthy"] = gateway_healthy

    manifest.save(data)
    log.info(f"✅ Manifest updated — health={health_status} tunnel={tunnel_healthy} gateway={gateway_healthy}")


if __name__ == "__main__":
    run_manifest_updater()
