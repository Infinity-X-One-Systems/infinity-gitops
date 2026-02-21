"""
Command Parser Agent — Infinity Invention Machine
Parses incoming operator commands from any source and normalizes them.
"""
from __future__ import annotations

import json
import os
import re
import sys
import uuid
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))
from src.core.base_agent import BaseAgent, IdeaContext, AgentResult, TAPLevel, log


INFINITY_KEYWORDS = {
    "/idea", "/invent", "/build", "/create", "/command",
    "infinity:", "idea:", "invent:", "build:",
}


def parse_command() -> None:
    """Main entry point — parse command and write GitHub outputs."""
    event_name = os.environ.get("EVENT_NAME", "workflow_dispatch")
    dispatch_command = os.environ.get("DISPATCH_COMMAND", "").strip()
    dispatch_priority = os.environ.get("DISPATCH_PRIORITY", "medium")
    dispatch_category = os.environ.get("DISPATCH_CATEGORY", "saas")
    dispatch_source = os.environ.get("DISPATCH_SOURCE", "workflow_dispatch")
    client_payload_raw = os.environ.get("CLIENT_PAYLOAD", "{}")
    issue_body = os.environ.get("ISSUE_BODY", "")
    issue_title = os.environ.get("ISSUE_TITLE", "")
    comment_body = os.environ.get("COMMENT_BODY", "")

    command_text = ""
    priority = dispatch_priority or "medium"
    category = dispatch_category or "saas"
    source = dispatch_source or event_name
    should_process = False

    if event_name == "workflow_dispatch":
        command_text = dispatch_command
        should_process = bool(command_text.strip())
        log.info(f"Workflow dispatch command: {command_text[:100]}")

    elif event_name == "repository_dispatch":
        try:
            payload = json.loads(client_payload_raw) if client_payload_raw else {}
        except json.JSONDecodeError:
            payload = {}
        command_text = (
            payload.get("command", "")
            or payload.get("idea", "")
            or payload.get("text", "")
        )
        priority = payload.get("priority", "medium")
        category = payload.get("category", "saas")
        source = payload.get("source", "repository_dispatch")
        should_process = bool(command_text.strip())
        log.info(f"Repository dispatch from {source}: {command_text[:100]}")

    elif event_name == "issues":
        # Check if new issue is an infinity command
        full_text = f"{issue_title} {issue_body}".lower()
        has_keyword = any(kw in full_text for kw in INFINITY_KEYWORDS)
        has_label_trigger = "[infinity-command]" in full_text or "[invent]" in full_text
        if has_keyword or has_label_trigger:
            command_text = f"{issue_title}: {issue_body}"[:2000]
            should_process = True
            source = "github-issue"
            log.info(f"Issue command detected: {issue_title[:100]}")

    elif event_name == "issue_comment":
        # Check for slash commands
        comment_lower = comment_body.strip().lower()
        if comment_lower.startswith(("/invent ", "/idea ", "/build ", "/create ")):
            command_text = comment_body.strip()
            should_process = True
            source = "issue-comment"
            log.info(f"Comment command detected: {comment_lower[:100]}")

    # Infer category from command text if not set
    if command_text and category == "saas":
        category = _infer_category(command_text)

    # Sanitize command text (no secrets, no injection)
    command_text = _sanitize(command_text)

    log.info(
        f"Parsed: command='{command_text[:60]}...' priority={priority} "
        f"category={category} source={source} should_process={should_process}"
    )

    _write_outputs(
        command_text=command_text,
        priority=priority,
        category=category,
        source=source,
        should_process="true" if should_process else "false",
    )


def _infer_category(text: str) -> str:
    """Infer industry category from command text."""
    text_lower = text.lower()
    mapping = {
        "fintech": ["fintech", "finance", "payment", "bank", "crypto", "blockchain", "trading"],
        "healthtech": ["health", "medical", "doctor", "patient", "clinic", "pharma", "wellness"],
        "legaltech": ["legal", "law", "contract", "compliance", "litigation", "attorney"],
        "proptech": ["real estate", "property", "mortgage", "rental", "housing"],
        "edtech": ["education", "learning", "school", "course", "training", "student"],
        "ecommerce": ["ecommerce", "shop", "store", "marketplace", "retail", "product"],
        "ai-tool": ["ai", "machine learning", "ml", "nlp", "vision", "llm", "chatbot"],
        "infrastructure": ["infrastructure", "devops", "cloud", "kubernetes", "docker", "cicd"],
    }
    for cat, keywords in mapping.items():
        if any(kw in text_lower for kw in keywords):
            return cat
    return "saas"


def _sanitize(text: str) -> str:
    """Remove potentially dangerous content from command text."""
    # Remove any env var patterns that could be injection
    text = re.sub(r"\$\{[^}]+\}", "[REDACTED]", text)
    text = re.sub(r"\$[A-Z_][A-Z0-9_]+", "[REDACTED]", text)
    # Limit length
    return text[:4000].strip()


def _write_outputs(**kwargs) -> None:
    """Write key=value pairs to GITHUB_OUTPUT."""
    gho = os.environ.get("GITHUB_OUTPUT", "")
    if not gho:
        for k, v in kwargs.items():
            print(f"OUTPUT: {k}={v}")
        return
    with open(gho, "a") as f:
        for k, v in kwargs.items():
            safe_v = str(v).replace("\n", " ").replace("\r", "")
            f.write(f"{k}={safe_v}\n")
    log.info(f"Outputs written: {list(kwargs.keys())}")


if __name__ == "__main__":
    parse_command()
