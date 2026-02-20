"""
Cloudflare Monitor — Checks Cloudflare tunnel and gateway health.
"""
from __future__ import annotations

import json
import os
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent))
from src.core.base_agent import log


def run_cloudflare_monitor() -> None:
    cf_token = os.environ.get("CLOUDFLARE_API_TOKEN", "")
    cf_zone = os.environ.get("CLOUDFLARE_ZONE_ID", "")
    cf_account = os.environ.get("CLOUDFLARE_ACCOUNT_ID", "")
    vizual_x_url = os.environ.get("VIZUAL_X_URL", "https://vizual-x.com")
    infinityxai_url = os.environ.get("INFINITYXAI_URL", "https://infinityxai.com")

    log.info("☁️ Cloudflare Monitor starting")

    tunnel_healthy = _check_url(vizual_x_url)
    gateway_healthy = _check_url(infinityxai_url)

    if cf_token and cf_account:
        tunnel_healthy = _check_cf_tunnels(cf_token, cf_account) and tunnel_healthy

    log.info(f"Tunnel: {'✅' if tunnel_healthy else '❌'} | Gateway: {'✅' if gateway_healthy else '❌'}")

    gho = os.environ.get("GITHUB_OUTPUT", "")
    if gho:
        with open(gho, "a") as f:
            f.write(f"tunnel_healthy={'true' if tunnel_healthy else 'false'}\n")
            f.write(f"gateway_healthy={'true' if gateway_healthy else 'false'}\n")


def _check_url(url: str) -> bool:
    """Simple HTTP reachability check."""
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "InfinityMonitor/1.0"})
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status < 500
    except Exception as e:
        log.warning(f"URL check failed {url}: {e}")
        return False


def _check_cf_tunnels(token: str, account: str) -> bool:
    """Check Cloudflare tunnel status via API."""
    try:
        url = f"https://api.cloudflare.com/client/v4/accounts/{account}/cfd_tunnel?status=active"
        req = urllib.request.Request(
            url,
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
            },
        )
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read())
            tunnels = data.get("result", [])
            healthy = all(t.get("status") == "healthy" for t in tunnels) if tunnels else True
            log.info(f"Found {len(tunnels)} Cloudflare tunnels, healthy={healthy}")
            return healthy
    except Exception as e:
        log.warning(f"Cloudflare tunnel check failed: {e}")
        return True  # Don't alert if we can't check (missing credentials)


if __name__ == "__main__":
    run_cloudflare_monitor()
