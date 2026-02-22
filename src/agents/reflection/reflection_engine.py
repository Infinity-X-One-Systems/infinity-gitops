"""
Infinity Reflection Engine
TAP Protocol: Policy > Authority > Truth
110% Protocol: Zero Failure, Zero Tech Debt, Governance First

Persistent, self-healing reflection layer that:
- Logs every workflow event and state transition
- Tracks performance, risk, and fix iteration metrics
- Syncs nightly to infinity-core-memory
- Provides rehydration data for autonomous state reconstruction
"""
from __future__ import annotations

import json
import logging
import os
import uuid
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional

log = logging.getLogger("infinity.reflection")

# ─────────────────────────────────────────────────────────────
# Constants
# ─────────────────────────────────────────────────────────────
REFLECTION_DIR = Path("infinity-admin-control-plane/reflection")
MEMORY_DIR = Path("infinity-core-memory/reflections")

EVENT_LOG = REFLECTION_DIR / "event_log.json"
PERFORMANCE_METRICS = REFLECTION_DIR / "performance_metrics.json"
RISK_METRICS = REFLECTION_DIR / "risk_metrics.json"
FIX_ITERATIONS = REFLECTION_DIR / "fix_iterations.json"
BENCHMARK_HISTORY = REFLECTION_DIR / "benchmark_history.json"


# ─────────────────────────────────────────────────────────────
# Enums
# ─────────────────────────────────────────────────────────────
class EventType(str, Enum):
    WORKFLOW_START = "workflow_start"
    WORKFLOW_COMPLETE = "workflow_complete"
    WORKFLOW_FAILURE = "workflow_failure"
    STATE_TRANSITION = "state_transition"
    AGENT_RUN = "agent_run"
    FIX_ATTEMPT = "fix_attempt"
    RELEASE_SNAPSHOT = "release_snapshot"
    MEMORY_SYNC = "memory_sync"
    REHYDRATION = "rehydration"
    HEALTH_CHECK = "health_check"
    AI_PROVIDER_SWITCH = "ai_provider_switch"
    BENCHMARK_RECORD = "benchmark_record"
    BILLING_EVENT = "billing_event"
    ORG_SYNC = "org_sync"


# ─────────────────────────────────────────────────────────────
# Data Classes
# ─────────────────────────────────────────────────────────────
@dataclass
class ReflectionEvent:
    """Single structured event in the reflection log."""
    event_id: str = field(default_factory=lambda: str(uuid.uuid4())[:12])
    event_type: EventType = EventType.WORKFLOW_START
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    workflow: str = ""
    idea_id: str = ""
    phase: str = ""
    status: str = "success"
    score: float = 0.0
    duration_seconds: float = 0.0
    provider: str = ""
    details: Dict[str, Any] = field(default_factory=dict)
    error: str = ""

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d["event_type"] = self.event_type.value
        return d


@dataclass
class FixIteration:
    """Tracks auto-fix iterations for a given idea/workflow."""
    idea_id: str
    workflow: str
    fix_count: int = 0
    last_fix: str = ""
    last_error: str = ""
    resolved: bool = False
    fix_history: List[Dict[str, Any]] = field(default_factory=list)


@dataclass
class BenchmarkRecord:
    """Single benchmark snapshot."""
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    overall_score: float = 0.0
    code_coverage: float = 0.0
    chaos_pass: bool = False
    playwright_pass: bool = False
    doc_complete: bool = False
    simulation_complete: bool = False
    financial_model_present: bool = False
    memory_snapshot_written: bool = False
    vulnerabilities_high: int = 0
    meets_110_threshold: bool = False
    idea_id: str = ""


# ─────────────────────────────────────────────────────────────
# Reflection Engine
# ─────────────────────────────────────────────────────────────
class ReflectionEngine:
    """
    Persistent reflection and observability layer for the IAGOF system.

    Responsibilities:
    - Append structured events to event_log.json
    - Track performance metrics per workflow/agent
    - Monitor risk scores and alert thresholds
    - Count fix iterations per idea
    - Record benchmark history snapshots
    - Sync data to infinity-core-memory on demand
    """

    def __init__(
        self,
        reflection_dir: Path = REFLECTION_DIR,
        memory_dir: Path = MEMORY_DIR,
    ) -> None:
        self.reflection_dir = reflection_dir
        self.memory_dir = memory_dir
        self._ensure_dirs()
        self._ensure_files()

    # ── Initialization ────────────────────────────────────────

    def _ensure_dirs(self) -> None:
        self.reflection_dir.mkdir(parents=True, exist_ok=True)
        self.memory_dir.mkdir(parents=True, exist_ok=True)

    def _ensure_files(self) -> None:
        defaults: Dict[Path, Any] = {
            EVENT_LOG: [],
            PERFORMANCE_METRICS: {"workflows": {}, "agents": {}, "last_updated": None},
            RISK_METRICS: {"current_risk": "low", "alerts": [], "history": []},
            FIX_ITERATIONS: {},
            BENCHMARK_HISTORY: {"records": [], "last_110_achieved": None},
        }
        for path, default in defaults.items():
            if not path.exists():
                self._write_json(path, default)

    # ── Core Event Logging ────────────────────────────────────

    def log_event(self, event: ReflectionEvent) -> None:
        """Append a structured event to the persistent event log."""
        events = self._read_json(EVENT_LOG, [])
        events.append(event.to_dict())
        # Keep last 5000 events to prevent unbounded growth
        if len(events) > 5000:
            events = events[-5000:]
        self._write_json(EVENT_LOG, events)
        log.info(f"[Reflection] event={event.event_type.value} idea={event.idea_id} status={event.status}")

    def log_workflow_start(self, workflow: str, idea_id: str = "", phase: str = "") -> str:
        """Log workflow start; returns the event_id for correlation."""
        event = ReflectionEvent(
            event_type=EventType.WORKFLOW_START,
            workflow=workflow,
            idea_id=idea_id,
            phase=phase,
            status="running",
        )
        self.log_event(event)
        return event.event_id

    def log_workflow_complete(
        self,
        workflow: str,
        idea_id: str = "",
        score: float = 0.0,
        duration_seconds: float = 0.0,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        """Log successful workflow completion and update performance metrics."""
        event = ReflectionEvent(
            event_type=EventType.WORKFLOW_COMPLETE,
            workflow=workflow,
            idea_id=idea_id,
            score=score,
            duration_seconds=duration_seconds,
            status="success",
            details=details or {},
        )
        self.log_event(event)
        self._update_performance(workflow, score, duration_seconds, success=True)

    def log_workflow_failure(
        self,
        workflow: str,
        idea_id: str = "",
        error: str = "",
        duration_seconds: float = 0.0,
    ) -> None:
        """Log workflow failure and increment fix counters."""
        event = ReflectionEvent(
            event_type=EventType.WORKFLOW_FAILURE,
            workflow=workflow,
            idea_id=idea_id,
            status="failure",
            error=error,
            duration_seconds=duration_seconds,
        )
        self.log_event(event)
        self._update_performance(workflow, 0.0, duration_seconds, success=False)
        self._increment_fix_counter(workflow, idea_id, error)

    def log_state_transition(
        self,
        from_state: str,
        to_state: str,
        idea_id: str = "",
        workflow: str = "",
    ) -> None:
        """Log a state machine transition."""
        event = ReflectionEvent(
            event_type=EventType.STATE_TRANSITION,
            workflow=workflow,
            idea_id=idea_id,
            phase=f"{from_state} → {to_state}",
            status="success",
            details={"from": from_state, "to": to_state},
        )
        self.log_event(event)

    def log_ai_provider_switch(
        self,
        from_provider: str,
        to_provider: str,
        reason: str = "",
        idea_id: str = "",
    ) -> None:
        """Log AI provider failover events."""
        event = ReflectionEvent(
            event_type=EventType.AI_PROVIDER_SWITCH,
            idea_id=idea_id,
            provider=to_provider,
            status="failover",
            details={"from": from_provider, "to": to_provider, "reason": reason},
        )
        self.log_event(event)

    def record_benchmark(self, record: BenchmarkRecord) -> None:
        """Append a benchmark snapshot and check 110% threshold."""
        history = self._read_json(BENCHMARK_HISTORY, {"records": [], "last_110_achieved": None})
        record.meets_110_threshold = record.overall_score >= 110.0
        history["records"].append(asdict(record))
        if record.meets_110_threshold:
            history["last_110_achieved"] = record.timestamp
        # Keep last 500 benchmark records
        if len(history["records"]) > 500:
            history["records"] = history["records"][-500:]
        self._write_json(BENCHMARK_HISTORY, history)
        event = ReflectionEvent(
            event_type=EventType.BENCHMARK_RECORD,
            idea_id=record.idea_id,
            score=record.overall_score,
            status="pass" if record.meets_110_threshold else "below_threshold",
        )
        self.log_event(event)

    # ── Memory Sync ───────────────────────────────────────────

    def sync_to_memory(self) -> bool:
        """
        Copy current reflection state to infinity-core-memory/reflections/.
        Returns True on success.
        """
        try:
            self.memory_dir.mkdir(parents=True, exist_ok=True)
            snapshot_name = f"reflection_snapshot_{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S')}.json"
            snapshot_path = self.memory_dir / snapshot_name

            snapshot = {
                "synced_at": datetime.now(timezone.utc).isoformat(),
                "event_log": self._read_json(EVENT_LOG, [])[-100:],  # last 100 events
                "performance_metrics": self._read_json(PERFORMANCE_METRICS, {}),
                "risk_metrics": self._read_json(RISK_METRICS, {}),
                "fix_iterations": self._read_json(FIX_ITERATIONS, {}),
                "benchmark_history": self._read_json(BENCHMARK_HISTORY, {}),
            }
            self._write_json(snapshot_path, snapshot)

            sync_event = ReflectionEvent(
                event_type=EventType.MEMORY_SYNC,
                status="success",
                details={"snapshot": str(snapshot_path)},
            )
            self.log_event(sync_event)
            log.info(f"[Reflection] Memory sync complete → {snapshot_path}")
            return True
        except Exception as exc:
            log.error(f"[Reflection] Memory sync failed: {exc}")
            return False

    # ── Rehydration ───────────────────────────────────────────

    def rehydrate_state(self) -> Dict[str, Any]:
        """
        Reconstruct current system state from reflection data.
        Used by auto-heal and startup sequences.
        """
        state = {
            "rehydrated_at": datetime.now(timezone.utc).isoformat(),
            "source": "reflection_engine",
            "performance": self._read_json(PERFORMANCE_METRICS, {}),
            "risk": self._read_json(RISK_METRICS, {}),
            "fix_iterations": self._read_json(FIX_ITERATIONS, {}),
            "last_events": self._read_json(EVENT_LOG, [])[-20:],
            "benchmark_summary": self._get_benchmark_summary(),
        }
        event = ReflectionEvent(
            event_type=EventType.REHYDRATION,
            status="success",
            details={"state_keys": list(state.keys())},
        )
        self.log_event(event)
        return state

    # ── Internal Helpers ──────────────────────────────────────

    def _update_performance(
        self,
        workflow: str,
        score: float,
        duration: float,
        success: bool,
    ) -> None:
        metrics = self._read_json(PERFORMANCE_METRICS, {"workflows": {}, "agents": {}, "last_updated": None})
        wf = metrics["workflows"].setdefault(workflow, {
            "runs": 0, "successes": 0, "failures": 0,
            "avg_score": 0.0, "avg_duration": 0.0,
        })
        wf["runs"] += 1
        if success:
            wf["successes"] += 1
        else:
            wf["failures"] += 1
        # Running average
        n = wf["runs"]
        wf["avg_score"] = ((wf["avg_score"] * (n - 1)) + score) / n
        wf["avg_duration"] = ((wf["avg_duration"] * (n - 1)) + duration) / n
        metrics["last_updated"] = datetime.now(timezone.utc).isoformat()
        self._write_json(PERFORMANCE_METRICS, metrics)

    def _increment_fix_counter(self, workflow: str, idea_id: str, error: str) -> None:
        iterations = self._read_json(FIX_ITERATIONS, {})
        key = f"{idea_id or 'global'}::{workflow}"
        entry = iterations.setdefault(key, {
            "idea_id": idea_id, "workflow": workflow,
            "fix_count": 0, "resolved": False,
            "last_error": "", "fix_history": [],
        })
        entry["fix_count"] += 1
        entry["last_fix"] = datetime.now(timezone.utc).isoformat()
        entry["last_error"] = error[:500]
        entry["fix_history"].append({
            "ts": datetime.now(timezone.utc).isoformat(),
            "error": error[:200],
        })
        self._write_json(FIX_ITERATIONS, iterations)

    def _get_benchmark_summary(self) -> Dict[str, Any]:
        history = self._read_json(BENCHMARK_HISTORY, {"records": [], "last_110_achieved": None})
        records = history.get("records", [])
        if not records:
            return {"total_records": 0, "last_110_achieved": None}
        last = records[-1]
        return {
            "total_records": len(records),
            "last_score": last.get("overall_score", 0.0),
            "last_110_achieved": history.get("last_110_achieved"),
            "meets_threshold": last.get("meets_110_threshold", False),
        }

    @staticmethod
    def _read_json(path: Path, default: Any) -> Any:
        try:
            if path.exists():
                with open(path) as f:
                    return json.load(f)
        except (json.JSONDecodeError, OSError) as exc:
            log.warning(f"[Reflection] Could not read {path}: {exc}")
        return default

    @staticmethod
    def _write_json(path: Path, data: Any) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w") as f:
            json.dump(data, f, indent=2, default=str)


# ─────────────────────────────────────────────────────────────
# CLI entry-point for GitHub Actions steps
# ─────────────────────────────────────────────────────────────
def _cli_main() -> None:
    import argparse

    parser = argparse.ArgumentParser(description="Infinity Reflection Engine CLI")
    sub = parser.add_subparsers(dest="cmd")

    log_cmd = sub.add_parser("log", help="Log a workflow event")
    log_cmd.add_argument("--type", choices=[e.value for e in EventType], required=True)
    log_cmd.add_argument("--workflow", default="")
    log_cmd.add_argument("--idea-id", default="")
    log_cmd.add_argument("--status", default="success")
    log_cmd.add_argument("--score", type=float, default=0.0)
    log_cmd.add_argument("--error", default="")

    sub.add_parser("sync", help="Sync reflection state to infinity-core-memory")
    sub.add_parser("rehydrate", help="Rehydrate system state from reflection data")

    args = parser.parse_args()
    engine = ReflectionEngine()

    if args.cmd == "log":
        event = ReflectionEvent(
            event_type=EventType(args.type),
            workflow=args.workflow,
            idea_id=args.idea_id,
            status=args.status,
            score=args.score,
            error=args.error,
        )
        engine.log_event(event)
        print(f"Event logged: {event.event_id}")

    elif args.cmd == "sync":
        ok = engine.sync_to_memory()
        print("Memory sync: OK" if ok else "Memory sync: FAILED")
        raise SystemExit(0 if ok else 1)

    elif args.cmd == "rehydrate":
        state = engine.rehydrate_state()
        print(json.dumps(state, indent=2, default=str))

    else:
        parser.print_help()


if __name__ == "__main__":
    _cli_main()
