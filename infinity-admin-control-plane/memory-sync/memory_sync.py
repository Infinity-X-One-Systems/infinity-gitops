"""
Infinity Memory Sync — Synchronise reflection state to infinity-core-memory
TAP Protocol: Policy > Authority > Truth

Run nightly via GitHub Actions to persist all reflection data.
"""
from __future__ import annotations

import json
import logging
import os
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict

log = logging.getLogger("infinity.memory_sync")

REFLECTION_DIR = Path("infinity-admin-control-plane/reflection")
STATE_FILE = Path("infinity-admin-control-plane/_STATE/state.json")
MEMORY_ROOT = Path("infinity-core-memory")
LONG_TERM_DIR = MEMORY_ROOT / "long_term"
SESSION_DIR = MEMORY_ROOT / "session"
REFLECTIONS_DIR = MEMORY_ROOT / "reflections"
SNAPSHOTS_DIR = MEMORY_ROOT / "rehydration_snapshots"
SYSTEM_PROMPTS_DIR = MEMORY_ROOT / "system_prompts"
PROMPT_SOURCE = Path("infinity-admin-control-plane/prompts/infinity_system_prompt.md")


def _write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w") as f:
        json.dump(data, f, indent=2, default=str)


def _read_json(path: Path, default: Any) -> Any:
    try:
        if path.exists():
            with open(path) as f:
                return json.load(f)
    except (json.JSONDecodeError, OSError) as exc:
        log.warning(f"Could not read {path}: {exc}")
    return default


def sync_reflection_to_memory() -> Dict[str, Any]:
    """Copy current reflection artifacts into infinity-core-memory/reflections."""
    REFLECTIONS_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S")
    snapshot_path = REFLECTIONS_DIR / f"reflection_{ts}.json"

    payload: Dict[str, Any] = {
        "synced_at": datetime.now(timezone.utc).isoformat(),
        "source": "memory_sync.py",
    }
    for fname in [
        "event_log.json",
        "performance_metrics.json",
        "risk_metrics.json",
        "fix_iterations.json",
        "benchmark_history.json",
    ]:
        src = REFLECTION_DIR / fname
        key = fname.replace(".json", "")
        payload[key] = _read_json(src, {})

    _write_json(snapshot_path, payload)
    log.info(f"Reflection synced to {snapshot_path}")
    return {"snapshot": str(snapshot_path), "synced_at": payload["synced_at"]}


def write_rehydration_snapshot() -> str:
    """Write a full system rehydration snapshot to infinity-core-memory."""
    SNAPSHOTS_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S")
    snapshot_path = SNAPSHOTS_DIR / f"snapshot_{ts}.json"

    snapshot = {
        "snapshot_at": datetime.now(timezone.utc).isoformat(),
        "state": _read_json(STATE_FILE, {}),
        "reflection_summary": {
            fname.replace(".json", ""): _read_json(REFLECTION_DIR / fname, {})
            for fname in [
                "performance_metrics.json",
                "risk_metrics.json",
                "benchmark_history.json",
            ]
        },
    }
    _write_json(snapshot_path, snapshot)

    # Update state.json memory section
    state = _read_json(STATE_FILE, {})
    if "memory" not in state:
        state["memory"] = {}
    state["memory"]["last_sync"] = datetime.now(timezone.utc).isoformat()
    state["memory"]["snapshot_count"] = len(list(SNAPSHOTS_DIR.glob("snapshot_*.json")))
    state["last_updated"] = datetime.now(timezone.utc).isoformat()
    _write_json(STATE_FILE, state)

    log.info(f"Rehydration snapshot written: {snapshot_path}")
    return str(snapshot_path)


def sync_system_prompts() -> None:
    """Copy the master system prompt to infinity-core-memory/system_prompts."""
    SYSTEM_PROMPTS_DIR.mkdir(parents=True, exist_ok=True)
    dest = SYSTEM_PROMPTS_DIR / "master_system_prompt.md"
    if PROMPT_SOURCE.exists():
        shutil.copy2(PROMPT_SOURCE, dest)
        log.info(f"System prompt synced to {dest}")


def run_full_sync() -> Dict[str, Any]:
    """Execute a full memory sync cycle."""
    reflection_result = sync_reflection_to_memory()
    snapshot_path = write_rehydration_snapshot()
    sync_system_prompts()
    return {
        "reflection_snapshot": reflection_result["snapshot"],
        "rehydration_snapshot": snapshot_path,
        "synced_at": datetime.now(timezone.utc).isoformat(),
    }


if __name__ == "__main__":
    import sys
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s — %(message)s")
    result = run_full_sync()
    print(json.dumps(result, indent=2))

    gho = os.environ.get("GITHUB_OUTPUT", "")
    if gho:
        with open(gho, "a") as f:
            f.write(f"synced_at={result['synced_at']}\n")
            f.write(f"rehydration_snapshot={result['rehydration_snapshot']}\n")
