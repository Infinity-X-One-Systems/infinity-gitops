"""
Infinity GitHub Org Sync — GraphQL-based org-wide repository indexing
TAP Protocol: Policy > Authority > Truth
110% Protocol: Zero Failure, Zero Tech Debt, Governance First

Nightly sync engine that:
- Queries all repos in Infinity-X-One-Systems via GraphQL
- Categorises each repo (core / sandbox / discovery / industry / tools / templates / memory / archives)
- Tracks PR health, validation matrix, deployment status, state, and risk score
- Feeds the Admin Control Plane dashboard API
- Supports billing optimisation via spend/action-minute tracking
"""
from __future__ import annotations

import json
import logging
import os
import urllib.request
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional

log = logging.getLogger("infinity.github_sync")

# ─────────────────────────────────────────────────────────────
# Constants
# ─────────────────────────────────────────────────────────────
SYNC_DIR = Path("infinity-admin-control-plane/github-sync")
INDEX_FILE = SYNC_DIR / "org_index.json"
BILLING_FILE = SYNC_DIR / "billing_summary.json"
DASHBOARD_FEED = Path("docs/dashboard-data.json")

GITHUB_GRAPHQL_URL = "https://api.github.com/graphql"
ORG_NAME = "Infinity-X-One-Systems"


# ─────────────────────────────────────────────────────────────
# Enums
# ─────────────────────────────────────────────────────────────
class RepoCategory(str, Enum):
    CORE = "core"
    SANDBOX = "sandbox"
    DISCOVERY = "discovery"
    INDUSTRY = "industry"
    TOOLS = "tools"
    TEMPLATES = "templates"
    MEMORY = "memory"
    ARCHIVES = "archives"
    UNKNOWN = "unknown"


# Topic/name → category mapping rules (first match wins)
CATEGORY_RULES: List[tuple] = [
    ("infinity-core", RepoCategory.CORE),
    ("infinity-gitops", RepoCategory.CORE),
    ("infinity-orchestrator", RepoCategory.CORE),
    ("infinity-admin", RepoCategory.CORE),
    ("memory", RepoCategory.MEMORY),
    ("sandbox", RepoCategory.SANDBOX),
    ("discovery", RepoCategory.DISCOVERY),
    ("template", RepoCategory.TEMPLATES),
    ("archive", RepoCategory.ARCHIVES),
    ("tool", RepoCategory.TOOLS),
]


# ─────────────────────────────────────────────────────────────
# Data Classes
# ─────────────────────────────────────────────────────────────
@dataclass
class RepoRecord:
    """Snapshot of a single repository in the org index."""
    name: str
    full_name: str
    description: str = ""
    url: str = ""
    category: RepoCategory = RepoCategory.UNKNOWN
    is_private: bool = False
    is_archived: bool = False
    is_fork: bool = False
    default_branch: str = "main"
    open_prs: int = 0
    open_issues: int = 0
    last_push: str = ""
    topics: List[str] = field(default_factory=list)
    # Health indicators
    has_codeql: bool = False
    has_dependabot: bool = False
    has_branch_protection: bool = False
    # Risk / state
    risk_score: float = 0.0
    state_column: str = "unknown"
    deployment_status: str = "unknown"
    # Validation matrix flags
    validation: Dict[str, bool] = field(default_factory=dict)
    # Sync metadata
    synced_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d["category"] = self.category.value
        return d

    @classmethod
    def from_graphql(cls, node: Dict[str, Any]) -> "RepoRecord":
        name = node.get("name", "")
        topics_edges = node.get("repositoryTopics", {}).get("edges", [])
        topics = [e["node"]["topic"]["name"] for e in topics_edges]
        category = _classify_repo(name, topics)
        open_prs = node.get("pullRequests", {}).get("totalCount", 0)
        open_issues = node.get("issues", {}).get("totalCount", 0)
        last_push = (node.get("pushedAt") or "")
        default_branch = (node.get("defaultBranchRef") or {}).get("name", "main")
        return cls(
            name=name,
            full_name=f"{ORG_NAME}/{name}",
            description=node.get("description") or "",
            url=node.get("url", ""),
            category=category,
            is_private=node.get("isPrivate", False),
            is_archived=node.get("isArchived", False),
            is_fork=node.get("isFork", False),
            default_branch=default_branch,
            open_prs=open_prs,
            open_issues=open_issues,
            last_push=last_push,
            topics=topics,
            risk_score=_calculate_risk(open_prs, open_issues, last_push),
        )


# ─────────────────────────────────────────────────────────────
# Org Sync Engine
# ─────────────────────────────────────────────────────────────
class OrgSyncEngine:
    """
    GraphQL-based org-wide repository sync and index builder.

    Responsibilities:
    - Paginate all repositories in the org via GitHub GraphQL API
    - Classify each repo into a category
    - Calculate risk scores and PR health
    - Write org_index.json for the Admin Control Plane
    - Write billing_summary.json with spend and action-minute data
    - Update docs/dashboard-data.json for GitHub Pages dashboard
    """

    def __init__(self, token: Optional[str] = None, org: str = ORG_NAME) -> None:
        self.token = token or os.environ.get("GITHUB_TOKEN", "")
        self.org = org
        SYNC_DIR.mkdir(parents=True, exist_ok=True)

    # ── Public API ────────────────────────────────────────────

    def run_full_sync(self) -> Dict[str, Any]:
        """Execute a full org sync and return the summary."""
        log.info(f"[OrgSync] Starting full sync for org: {self.org}")
        repos = self._fetch_all_repos()
        records = [RepoRecord.from_graphql(r) for r in repos]
        index = self._build_index(records)
        self._write_json(INDEX_FILE, index)
        log.info(f"[OrgSync] Indexed {len(records)} repositories")

        billing = self._fetch_billing_summary()
        self._write_json(BILLING_FILE, billing)

        dashboard = self._build_dashboard_feed(records, billing)
        self._write_json(DASHBOARD_FEED, dashboard)
        log.info("[OrgSync] Dashboard feed updated")

        return {
            "repos_synced": len(records),
            "categories": {c.value: sum(1 for r in records if r.category == c) for c in RepoCategory},
            "billing_summary": billing,
            "synced_at": datetime.now(timezone.utc).isoformat(),
        }

    # ── GraphQL Queries ───────────────────────────────────────

    def _fetch_all_repos(self) -> List[Dict[str, Any]]:
        """Paginate through all org repositories via GraphQL."""
        repos: List[Dict[str, Any]] = []
        cursor: Optional[str] = None

        while True:
            data = self._graphql(self._repos_query(cursor))
            org_data = data.get("data", {}).get("organization", {})
            page = org_data.get("repositories", {})
            edges = page.get("edges", [])
            repos.extend(e["node"] for e in edges)

            page_info = page.get("pageInfo", {})
            if not page_info.get("hasNextPage"):
                break
            cursor = page_info.get("endCursor")

        return repos

    def _repos_query(self, after: Optional[str] = None) -> str:
        after_clause = f', after: "{after}"' if after else ""
        return f"""
        query {{
          organization(login: "{self.org}") {{
            repositories(first: 100, orderBy: {{field: PUSHED_AT, direction: DESC}}{after_clause}) {{
              pageInfo {{ hasNextPage endCursor }}
              edges {{
                node {{
                  name url description isPrivate isArchived isFork pushedAt
                  defaultBranchRef {{ name }}
                  pullRequests(states: OPEN) {{ totalCount }}
                  issues(states: OPEN) {{ totalCount }}
                  repositoryTopics(first: 10) {{
                    edges {{ node {{ topic {{ name }} }} }}
                  }}
                }}
              }}
            }}
          }}
        }}
        """

    def _fetch_billing_summary(self) -> Dict[str, Any]:
        """Fetch GitHub Actions billing data for the org."""
        try:
            url = f"https://api.github.com/orgs/{self.org}/settings/billing/actions"
            req = urllib.request.Request(
                url,
                headers={
                    "Authorization": f"Bearer {self.token}",
                    "Accept": "application/vnd.github+json",
                    "X-GitHub-Api-Version": "2022-11-28",
                },
                method="GET",
            )
            with urllib.request.urlopen(req, timeout=30) as resp:
                data = json.loads(resp.read())
            return {
                "total_minutes_used": data.get("total_minutes_used", 0),
                "total_paid_minutes_used": data.get("total_paid_minutes_used", 0),
                "included_minutes": data.get("included_minutes", 0),
                "minutes_used_breakdown": data.get("minutes_used_breakdown", {}),
                "fetched_at": datetime.now(timezone.utc).isoformat(),
                "optimization_recommendations": self._billing_recommendations(data),
            }
        except Exception as exc:
            log.warning(f"[OrgSync] Billing fetch failed (non-fatal): {exc}")
            return {"error": str(exc), "fetched_at": datetime.now(timezone.utc).isoformat()}

    def _billing_recommendations(self, billing: Dict[str, Any]) -> List[str]:
        """Generate billing optimisation recommendations."""
        recs: List[str] = []
        total = billing.get("total_minutes_used", 0)
        included = billing.get("included_minutes", 0)
        paid = billing.get("total_paid_minutes_used", 0)

        if paid > 0:
            recs.append(f"⚠️ {paid} paid minutes used — migrate high-frequency workflows to self-hosted runners.")
        if total > included * 0.8:
            recs.append("⚠️ Over 80% of included minutes consumed — consider caching and matrix optimisation.")

        breakdown = billing.get("minutes_used_breakdown", {})
        macos = breakdown.get("MACOS", 0)
        if macos > 0:
            recs.append(f"ℹ️ {macos} macOS minutes used (10x multiplier) — migrate to ubuntu-latest where possible.")
        if not recs:
            recs.append("✅ Billing within optimal thresholds.")
        return recs

    # ── Index & Dashboard Building ────────────────────────────

    def _build_index(self, records: List[RepoRecord]) -> Dict[str, Any]:
        categories: Dict[str, List[Dict]] = {c.value: [] for c in RepoCategory}
        for r in records:
            categories[r.category.value].append(r.to_dict())

        return {
            "org": self.org,
            "synced_at": datetime.now(timezone.utc).isoformat(),
            "total_repos": len(records),
            "categories": categories,
            "high_risk_repos": [
                r.to_dict() for r in records if r.risk_score >= 7.0
            ],
            "pr_health": {
                "total_open_prs": sum(r.open_prs for r in records),
                "repos_with_open_prs": [r.name for r in records if r.open_prs > 0],
            },
        }

    def _build_dashboard_feed(
        self,
        records: List[RepoRecord],
        billing: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Build the JSON feed consumed by the Admin Control Plane dashboard."""
        existing: Dict[str, Any] = {}
        if DASHBOARD_FEED.exists():
            try:
                with open(DASHBOARD_FEED) as f:
                    existing = json.load(f)
            except (json.JSONDecodeError, OSError):
                pass

        return {
            **existing,
            "last_org_sync": datetime.now(timezone.utc).isoformat(),
            "org": self.org,
            "total_repos": len(records),
            "repo_summary": [
                {
                    "name": r.name,
                    "category": r.category.value,
                    "open_prs": r.open_prs,
                    "open_issues": r.open_issues,
                    "risk_score": r.risk_score,
                    "last_push": r.last_push,
                    "url": r.url,
                }
                for r in sorted(records, key=lambda x: x.risk_score, reverse=True)[:50]
            ],
            "billing": billing,
            "category_counts": {
                c.value: sum(1 for r in records if r.category == c) for c in RepoCategory
            },
        }

    # ── GraphQL Client ────────────────────────────────────────

    def _graphql(self, query: str) -> Dict[str, Any]:
        payload = json.dumps({"query": query}).encode()
        req = urllib.request.Request(
            GITHUB_GRAPHQL_URL,
            data=payload,
            headers={
                "Authorization": f"Bearer {self.token}",
                "Content-Type": "application/json",
                "Accept": "application/vnd.github+json",
            },
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.loads(resp.read())
        if "errors" in data:
            raise RuntimeError(f"GraphQL errors: {data['errors']}")
        return data

    @staticmethod
    def _write_json(path: Path, data: Any) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w") as f:
            json.dump(data, f, indent=2, default=str)


# ─────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────
def _classify_repo(name: str, topics: List[str]) -> RepoCategory:
    combined = (name + " " + " ".join(topics)).lower()
    for pattern, category in CATEGORY_RULES:
        if pattern in combined:
            return category
    return RepoCategory.UNKNOWN


def _calculate_risk(open_prs: int, open_issues: int, last_push: str) -> float:
    """Simple risk score 0–10 based on PR backlog, issues, and staleness."""
    score = 0.0
    score += min(open_prs * 0.5, 3.0)
    score += min(open_issues * 0.2, 2.0)
    if last_push:
        try:
            pushed = datetime.fromisoformat(last_push.replace("Z", "+00:00"))
            days_stale = (datetime.now(timezone.utc) - pushed).days
            score += min(days_stale / 30, 5.0)
        except ValueError:
            pass
    return round(min(score, 10.0), 1)


# ─────────────────────────────────────────────────────────────
# CLI entry-point
# ─────────────────────────────────────────────────────────────
def _cli_main() -> None:
    import argparse

    parser = argparse.ArgumentParser(description="Infinity Org Sync CLI")
    sub = parser.add_subparsers(dest="cmd")
    sub.add_parser("sync", help="Run full org sync")
    sub.add_parser("billing", help="Fetch billing summary only")

    args = parser.parse_args()
    engine = OrgSyncEngine()

    if args.cmd == "sync":
        summary = engine.run_full_sync()
        print(json.dumps(summary, indent=2))

    elif args.cmd == "billing":
        billing = engine._fetch_billing_summary()
        print(json.dumps(billing, indent=2))

    else:
        parser.print_help()


if __name__ == "__main__":
    _cli_main()
