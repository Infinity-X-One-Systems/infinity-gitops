"""
Infinity Invention Machine — Core Agent Base
TAP Protocol: Policy > Authority > Truth
110% Protocol: Zero Failure, Zero Tech Debt, Governance First
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
import sys
import time
import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional

# ─────────────────────────────────────────────────────────────
# Logging Setup
# ─────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
    datefmt="%Y-%m-%dT%H:%M:%SZ",
)
log = logging.getLogger("infinity.core")


# ─────────────────────────────────────────────────────────────
# Constants
# ─────────────────────────────────────────────────────────────
INFINITY_DIR = Path(".infinity")
GENESIS_MANIFEST = Path("genesis_manifest.json")
TARGET_BENCHMARK = 110.0
QUALITY_THRESHOLD = 0.85


# ─────────────────────────────────────────────────────────────
# Enums
# ─────────────────────────────────────────────────────────────
class AgentStatus(str, Enum):
    IDLE = "idle"
    RUNNING = "running"
    COMPLETE = "complete"
    FAILED = "failed"
    HEALING = "healing"


class PipelinePhase(str, Enum):
    COMMAND_INTAKE = "command_intake"
    DISCOVERY = "discovery"
    EVOLUTION_DOCS = "evolution_docs"
    CODEGEN = "codegen"
    CHAOS_TEST = "chaos_test"
    VALIDATION = "validation"
    AUTO_FIX = "auto_fix"
    DELIVERY = "delivery"
    COMPLETE = "complete"


class TAPLevel(str, Enum):
    """TAP Protocol compliance levels"""
    POLICY = "policy"       # Highest authority
    AUTHORITY = "authority"  # Delegated authority
    TRUTH = "truth"         # Ground truth / verified data


# ─────────────────────────────────────────────────────────────
# Data Classes
# ─────────────────────────────────────────────────────────────
@dataclass
class AgentResult:
    """Standardized result from any agent operation"""
    success: bool
    score: float = 0.0
    data: Dict[str, Any] = field(default_factory=dict)
    errors: List[str] = field(default_factory=list)
    metrics: Dict[str, Any] = field(default_factory=dict)
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_github_outputs(self) -> None:
        """Write outputs to GitHub Actions GITHUB_OUTPUT"""
        github_output = os.environ.get("GITHUB_OUTPUT", "")
        if not github_output:
            return
        with open(github_output, "a") as f:
            f.write(f"success={'true' if self.success else 'false'}\n")
            f.write(f"score={self.score:.1f}\n")
            for key, value in self.data.items():
                safe_value = str(value).replace("\n", " ").replace("\r", "")
                f.write(f"{key}={safe_value}\n")

    def to_step_summary(self, title: str) -> None:
        """Write step summary to GITHUB_STEP_SUMMARY"""
        summary_file = os.environ.get("GITHUB_STEP_SUMMARY", "")
        if not summary_file:
            return
        lines = [
            f"# {title}",
            "",
            f"**Status:** {'✅ SUCCESS' if self.success else '❌ FAILED'}",
            f"**Score:** {self.score:.1f}%",
            f"**Timestamp:** {self.timestamp}",
            "",
        ]
        if self.metrics:
            lines.extend(["## Metrics", "| Key | Value |", "|-----|-------|"])
            for k, v in self.metrics.items():
                lines.append(f"| {k} | {v} |")
        if self.errors:
            lines.extend(["", "## Errors"])
            for err in self.errors:
                lines.append(f"- ❌ {err}")
        with open(summary_file, "a") as f:
            f.write("\n".join(lines) + "\n")


@dataclass
class IdeaContext:
    """Full context for an idea flowing through the pipeline"""
    idea_id: str
    command_text: str
    priority: str = "medium"
    category: str = "saas"
    source: str = "workflow_dispatch"
    issue_number: Optional[int] = None
    current_phase: PipelinePhase = PipelinePhase.COMMAND_INTAKE
    discovery_score: float = 0.0
    validation_score: float = 0.0
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    metadata: Dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_env(cls) -> "IdeaContext":
        """Load context from environment variables"""
        idea_id = os.environ.get("IDEA_ID") or str(uuid.uuid4())[:8]
        return cls(
            idea_id=idea_id,
            command_text=os.environ.get("COMMAND_TEXT", ""),
            priority=os.environ.get("PRIORITY", "medium"),
            category=os.environ.get("CATEGORY", "saas"),
            source=os.environ.get("SOURCE", "workflow_dispatch"),
            issue_number=int(n) if (n := os.environ.get("ISSUE_NUMBER", "")) else None,
        )

    def save(self) -> None:
        """Persist context to .infinity directory"""
        INFINITY_DIR.mkdir(parents=True, exist_ok=True)
        ctx_file = INFINITY_DIR / f"idea-{self.idea_id}.json"
        with open(ctx_file, "w") as f:
            json.dump(self.__dict__, f, indent=2, default=str)
        log.info(f"Context saved: {ctx_file}")

    @classmethod
    def load(cls, idea_id: str) -> Optional["IdeaContext"]:
        """Load persisted context"""
        ctx_file = INFINITY_DIR / f"idea-{idea_id}.json"
        if not ctx_file.exists():
            return None
        with open(ctx_file) as f:
            data = json.load(f)
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})


# ─────────────────────────────────────────────────────────────
# Base Agent
# ─────────────────────────────────────────────────────────────
class BaseAgent(ABC):
    """Abstract base class for all Infinity agents"""

    def __init__(self, name: str, tap_level: TAPLevel = TAPLevel.AUTHORITY):
        self.name = name
        self.tap_level = tap_level
        self.status = AgentStatus.IDLE
        self.log = logging.getLogger(f"infinity.agent.{name.lower().replace(' ', '_')}")

    @abstractmethod
    async def run(self, context: IdeaContext) -> AgentResult:
        """Main agent execution — must be implemented"""
        ...

    def execute(self, context: IdeaContext) -> AgentResult:
        """Synchronous wrapper for run()"""
        self.status = AgentStatus.RUNNING
        self.log.info(f"🚀 Starting agent: {self.name}")
        try:
            result = asyncio.run(self.run(context))
            self.status = AgentStatus.COMPLETE if result.success else AgentStatus.FAILED
            self.log.info(f"✅ Agent complete: {self.name} — score={result.score:.1f}%")
            return result
        except Exception as exc:
            self.status = AgentStatus.FAILED
            self.log.exception(f"❌ Agent failed: {self.name}")
            return AgentResult(
                success=False,
                score=0.0,
                errors=[str(exc)],
            )

    def _ensure_dirs(self, *paths: Path) -> None:
        for p in paths:
            p.mkdir(parents=True, exist_ok=True)

    def _write_output(self, key: str, value: Any) -> None:
        """Write a single GitHub Actions output"""
        gho = os.environ.get("GITHUB_OUTPUT", "")
        if gho:
            with open(gho, "a") as f:
                safe = str(value).replace("\n", " ").replace("\r", "")
                f.write(f"{key}={safe}\n")

    def _set_complete(self, score: float = 100.0, **extra) -> None:
        """Convenience: write completion outputs"""
        self._write_output("complete", "true")
        self._write_output("score", f"{score:.1f}")
        self._write_output("passed", "true" if score >= QUALITY_THRESHOLD * 100 else "false")
        for k, v in extra.items():
            self._write_output(k, v)


# ─────────────────────────────────────────────────────────────
# Genesis Manifest Manager
# ─────────────────────────────────────────────────────────────
class ManifestManager:
    """Manages the genesis_manifest.json system state file"""

    def __init__(self, path: Path = GENESIS_MANIFEST):
        self.path = path

    def load(self) -> Dict[str, Any]:
        if self.path.exists():
            with open(self.path) as f:
                return json.load(f)
        return self._default_manifest()

    def save(self, data: Dict[str, Any]) -> None:
        data["last_updated"] = datetime.now(timezone.utc).isoformat()
        with open(self.path, "w") as f:
            json.dump(data, f, indent=2)

    def update(self, **updates) -> Dict[str, Any]:
        data = self.load()
        self._deep_update(data, updates)
        self.save(data)
        return data

    def record_heartbeat(self, health_status: str = "healthy") -> None:
        self.update(
            system_health={"overall_status": health_status, "last_health_check": datetime.now(timezone.utc).isoformat()}
        )

    def _default_manifest(self) -> Dict[str, Any]:
        return {
            "version": "2.0.0",
            "system": "Infinity Invention Machine",
            "epoch": 1,
            "status": "active",
            "philosophy": "Zero Human Hands — Autonomous Recursive Self-Improvement",
            "tap_protocol": {"policy": True, "authority": True, "truth": True},
            "benchmark_target": TARGET_BENCHMARK,
            "active_pipelines": [],
            "metrics": {
                "ideas_processed": 0,
                "systems_built": 0,
                "systems_delivered": 0,
                "total_discovery_cycles": 0,
                "average_score": 0.0,
            },
            "system_health": {
                "overall_status": "healthy",
                "last_health_check": None,
            },
            "cloudflare": {
                "tunnel_healthy": None,
                "gateway_healthy": None,
            },
            "last_updated": None,
            "configuration": {
                "autonomous_mode": True,
                "auto_merge_enabled": True,
                "quality_threshold": QUALITY_THRESHOLD,
                "target_benchmark": TARGET_BENCHMARK,
            },
        }

    @staticmethod
    def _deep_update(target: Dict, updates: Dict) -> None:
        for k, v in updates.items():
            if isinstance(v, dict) and k in target and isinstance(target[k], dict):
                ManifestManager._deep_update(target[k], v)
            else:
                target[k] = v


# ─────────────────────────────────────────────────────────────
# GitHub API Helper
# ─────────────────────────────────────────────────────────────
class GitHubClient:
    """Lightweight wrapper around GitHub REST API"""

    def __init__(self):
        self.token = os.environ.get("GITHUB_TOKEN", "")
        self.repo = os.environ.get("GITHUB_REPOSITORY", "")
        if "/" in self.repo:
            self.owner, self.repo_name = self.repo.split("/", 1)
        else:
            self.owner = os.environ.get("ORG_NAME", "Infinity-X-One-Systems")
            self.repo_name = self.repo or "infinity-gitops"

    def _headers(self) -> Dict[str, str]:
        return {
            "Authorization": f"Bearer {self.token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        }

    def create_issue(self, title: str, body: str, labels: List[str] = None) -> Optional[Dict]:
        import urllib.request
        labels = labels or []
        payload = json.dumps({"title": title, "body": body, "labels": labels}).encode()
        url = f"https://api.github.com/repos/{self.owner}/{self.repo_name}/issues"
        req = urllib.request.Request(url, data=payload, headers=self._headers(), method="POST")
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                return json.loads(resp.read())
        except Exception as e:
            log.error(f"create_issue failed: {e}")
            return None

    def create_comment(self, issue_number: int, body: str) -> Optional[Dict]:
        import urllib.request
        payload = json.dumps({"body": body}).encode()
        url = f"https://api.github.com/repos/{self.owner}/{self.repo_name}/issues/{issue_number}/comments"
        req = urllib.request.Request(url, data=payload, headers=self._headers(), method="POST")
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                return json.loads(resp.read())
        except Exception as e:
            log.error(f"create_comment failed: {e}")
            return None

    def add_labels(self, issue_number: int, labels: List[str]) -> bool:
        import urllib.request
        payload = json.dumps({"labels": labels}).encode()
        url = f"https://api.github.com/repos/{self.owner}/{self.repo_name}/issues/{issue_number}/labels"
        req = urllib.request.Request(url, data=payload, headers=self._headers(), method="POST")
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                return resp.status == 200
        except Exception as e:
            log.error(f"add_labels failed: {e}")
            return False
