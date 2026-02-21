"""
Blueprint Generator — Creates detailed system blueprint and roadmap from evolution docs.
"""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent))
from src.core.base_agent import INFINITY_DIR, log

EVOLUTION_DIR = INFINITY_DIR / "evolution"


def run_blueprint_generator() -> None:
    idea_id = os.environ.get("IDEA_ID", "scheduled")
    issue_number_str = os.environ.get("ISSUE_NUMBER", "")

    EVOLUTION_DIR.mkdir(parents=True, exist_ok=True)

    # Load package
    pkg = _load_json(EVOLUTION_DIR / f"package-{idea_id}.json")
    final = _load_json(INFINITY_DIR / "final" / f"final-{idea_id}.json")
    invention = final.get("invention", {})

    system_name = pkg.get("system_name") or invention.get("system_name", f"InfinitySystem-{idea_id}")
    log.info(f"🗺️ Blueprint Generator — {system_name}")

    # Generate GitHub-compatible project board JSON
    project_board = _gen_project_board(idea_id, system_name, invention)
    with open(EVOLUTION_DIR / f"project-board-{idea_id}.json", "w") as f:
        json.dump(project_board, f, indent=2)

    log.info(f"✅ Blueprint & roadmap generated")


def _gen_project_board(idea_id: str, name: str, inv: dict) -> dict:
    """Generate GitHub Projects-compatible structure."""
    features = inv.get("features", [])
    return {
        "name": f"{name} — Development Board",
        "description": f"Autonomous build board for {name} | idea-{idea_id}",
        "columns": [
            {
                "name": "📋 Backlog",
                "cards": [
                    {"title": f"Implement: {f}", "type": "feature", "priority": "medium"}
                    for f in features
                ],
            },
            {
                "name": "🔄 In Progress",
                "cards": [],
            },
            {
                "name": "🔍 In Review",
                "cards": [],
            },
            {
                "name": "✅ Done",
                "cards": [
                    {"title": "Discovery Engine Complete", "type": "milestone"},
                    {"title": "Evolution Documents Generated", "type": "milestone"},
                ],
            },
        ],
        "milestones": [
            {"title": "MVP Launch", "description": "Core features working", "due": "+60 days"},
            {"title": "Beta Release", "description": "All features, limited users", "due": "+90 days"},
            {"title": "Production Launch", "description": "Full production deployment", "due": "+120 days"},
        ],
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }


def _load_json(path: Path) -> dict:
    if path.exists():
        with open(path) as f:
            return json.load(f)
    return {}


if __name__ == "__main__":
    run_blueprint_generator()
