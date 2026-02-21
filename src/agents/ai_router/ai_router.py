"""
Infinity AI Provider Router
TAP Protocol: Policy > Authority > Truth
110% Protocol: Zero Failure, Zero Tech Debt, Governance First

Multi-provider AI abstraction layer with:
- Automatic failover routing (Ollama → Groq → Gemini → Vertex AI)
- Rate limit monitoring and token budgeting
- Provider health checks
- All decisions logged to the Reflection Engine
"""
from __future__ import annotations

import json
import logging
import os
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

log = logging.getLogger("infinity.ai_router")


# ─────────────────────────────────────────────────────────────
# Enums & Config
# ─────────────────────────────────────────────────────────────
class AIProvider(str, Enum):
    OLLAMA = "ollama"
    GROQ = "groq"
    GEMINI = "gemini"
    VERTEX = "vertex"
    OPENAI = "openai"


# Ordered failover chain: local first, then cloud fallbacks
FAILOVER_CHAIN: List[AIProvider] = [
    AIProvider.OLLAMA,
    AIProvider.GROQ,
    AIProvider.GEMINI,
    AIProvider.VERTEX,
]


@dataclass
class RouterConfig:
    """Runtime configuration for the AI router."""
    default_provider: AIProvider = AIProvider.OLLAMA
    failover_chain: List[AIProvider] = field(default_factory=lambda: list(FAILOVER_CHAIN))
    max_retries: int = 3
    request_timeout: int = 60
    token_budget_per_day: int = 500_000
    # Provider-specific settings
    ollama_base_url: str = field(
        default_factory=lambda: os.environ.get("OLLAMA_BASE_URL", "http://localhost:11434")
    )
    ollama_model: str = field(
        default_factory=lambda: os.environ.get("OLLAMA_MODEL", "llama3")
    )
    groq_api_key: str = field(
        default_factory=lambda: os.environ.get("GROQ_API_KEY", "")
    )
    groq_model: str = field(
        default_factory=lambda: os.environ.get("GROQ_MODEL", "llama3-8b-8192")
    )
    gemini_api_key: str = field(
        default_factory=lambda: os.environ.get("GEMINI_API_KEY", "")
    )
    gemini_model: str = field(
        default_factory=lambda: os.environ.get("GEMINI_MODEL", "gemini-1.5-flash")
    )
    vertex_project: str = field(
        default_factory=lambda: os.environ.get("VERTEX_PROJECT", "")
    )
    vertex_location: str = field(
        default_factory=lambda: os.environ.get("VERTEX_LOCATION", "us-central1")
    )
    vertex_model: str = field(
        default_factory=lambda: os.environ.get("VERTEX_MODEL", "gemini-1.5-pro")
    )
    openai_api_key: str = field(
        default_factory=lambda: os.environ.get("OPENAI_API_KEY", "")
    )
    openai_model: str = field(
        default_factory=lambda: os.environ.get("OPENAI_MODEL", "gpt-4o-mini")
    )


@dataclass
class ProviderHealth:
    """Health state for a single provider."""
    provider: AIProvider
    healthy: bool = True
    last_check: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    consecutive_failures: int = 0
    tokens_used_today: int = 0
    rate_limited: bool = False
    last_error: str = ""


@dataclass
class RouteResult:
    """Result from a routed AI request."""
    provider: AIProvider
    content: str
    tokens_used: int = 0
    latency_ms: float = 0.0
    success: bool = True
    error: str = ""
    failover_used: bool = False
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> Dict[str, Any]:
        return {
            "provider": self.provider.value,
            "content": self.content,
            "tokens_used": self.tokens_used,
            "latency_ms": self.latency_ms,
            "success": self.success,
            "error": self.error,
            "failover_used": self.failover_used,
            "timestamp": self.timestamp,
        }


# ─────────────────────────────────────────────────────────────
# AI Router
# ─────────────────────────────────────────────────────────────
class AIRouter:
    """
    Sovereign AI provider abstraction with deterministic failover routing.

    Provider selection rules:
      1. Default: Local Ollama (self-hosted, zero cost, sovereign)
      2. Fallback: Groq (fast inference, generous free tier)
      3. Fallback: Gemini (Google Cloud)
      4. Fallback: Vertex AI (Google Cloud enterprise)

    All provider decisions are logged for reflection engine consumption.
    """

    def __init__(self, config: Optional[RouterConfig] = None) -> None:
        self.config = config or RouterConfig()
        self.health: Dict[AIProvider, ProviderHealth] = {
            p: ProviderHealth(provider=p) for p in AIProvider
        }
        self._decision_log: List[Dict[str, Any]] = []

    # ── Public API ────────────────────────────────────────────

    def complete(
        self,
        prompt: str,
        system: str = "",
        max_tokens: int = 2048,
        idea_id: str = "",
        require_provider: Optional[AIProvider] = None,
    ) -> RouteResult:
        """
        Route a completion request through the provider chain.
        Returns the first successful response.
        """
        chain = (
            [require_provider] if require_provider else self.config.failover_chain
        )
        first_provider = chain[0]
        failover_used = False

        for provider in chain:
            if not self._is_available(provider):
                log.info(f"[AIRouter] {provider.value} unavailable, skipping")
                continue

            if provider != first_provider:
                failover_used = True
                self._log_decision("failover", first_provider, provider, idea_id)

            start = time.monotonic()
            try:
                result = self._dispatch(provider, prompt, system, max_tokens)
                latency_ms = (time.monotonic() - start) * 1000
                result.latency_ms = latency_ms
                result.failover_used = failover_used

                self._record_success(provider, result.tokens_used)
                self._log_decision("success", provider, provider, idea_id, latency_ms=latency_ms)
                log.info(
                    f"[AIRouter] provider={provider.value} tokens={result.tokens_used}"
                    f" latency={latency_ms:.0f}ms failover={failover_used}"
                )
                return result

            except Exception as exc:
                latency_ms = (time.monotonic() - start) * 1000
                self._record_failure(provider, str(exc))
                self._log_decision("failure", provider, provider, idea_id, error=str(exc))
                log.warning(f"[AIRouter] {provider.value} failed: {exc}")

        # All providers exhausted
        log.error("[AIRouter] All providers failed")
        return RouteResult(
            provider=chain[-1],
            content="",
            success=False,
            error="All AI providers failed or unavailable",
            failover_used=True,
        )

    def health_check(self) -> Dict[AIProvider, bool]:
        """Check health of all configured providers."""
        results: Dict[AIProvider, bool] = {}
        for provider in AIProvider:
            results[provider] = self._probe_provider(provider)
            self.health[provider].healthy = results[provider]
            self.health[provider].last_check = datetime.now(timezone.utc).isoformat()
        return results

    def get_health_report(self) -> Dict[str, Any]:
        """Return a JSON-serialisable health report."""
        return {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "providers": {
                p.value: {
                    "healthy": h.healthy,
                    "last_check": h.last_check,
                    "consecutive_failures": h.consecutive_failures,
                    "tokens_used_today": h.tokens_used_today,
                    "rate_limited": h.rate_limited,
                }
                for p, h in self.health.items()
            },
            "decision_log_count": len(self._decision_log),
        }

    def get_decision_log(self) -> List[Dict[str, Any]]:
        """Return the in-memory decision log (reflection engine consumes this)."""
        return list(self._decision_log)

    # ── Provider Dispatch ─────────────────────────────────────

    def _dispatch(
        self,
        provider: AIProvider,
        prompt: str,
        system: str,
        max_tokens: int,
    ) -> RouteResult:
        """Dispatch to the appropriate provider implementation."""
        dispatch_map = {
            AIProvider.OLLAMA: self._call_ollama,
            AIProvider.GROQ: self._call_groq,
            AIProvider.GEMINI: self._call_gemini,
            AIProvider.VERTEX: self._call_vertex,
            AIProvider.OPENAI: self._call_openai,
        }
        handler = dispatch_map.get(provider)
        if handler is None:
            raise ValueError(f"No handler for provider: {provider}")
        return handler(prompt, system, max_tokens)

    def _call_ollama(self, prompt: str, system: str, max_tokens: int) -> RouteResult:
        """Call local Ollama instance."""
        import urllib.request

        payload = json.dumps({
            "model": self.config.ollama_model,
            "prompt": f"{system}\n\n{prompt}" if system else prompt,
            "stream": False,
            "options": {"num_predict": max_tokens},
        }).encode()

        req = urllib.request.Request(
            f"{self.config.ollama_base_url}/api/generate",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=self.config.request_timeout) as resp:
            data = json.loads(resp.read())

        content = data.get("response", "")
        tokens = data.get("eval_count", len(content.split()))
        return RouteResult(provider=AIProvider.OLLAMA, content=content, tokens_used=tokens)

    def _call_groq(self, prompt: str, system: str, max_tokens: int) -> RouteResult:
        """Call Groq inference API."""
        import urllib.request

        if not self.config.groq_api_key:
            raise ValueError("GROQ_API_KEY not configured")

        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})

        payload = json.dumps({
            "model": self.config.groq_model,
            "messages": messages,
            "max_tokens": max_tokens,
        }).encode()

        req = urllib.request.Request(
            "https://api.groq.com/openai/v1/chat/completions",
            data=payload,
            headers={
                "Authorization": f"Bearer {self.config.groq_api_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=self.config.request_timeout) as resp:
            data = json.loads(resp.read())

        content = data["choices"][0]["message"]["content"]
        tokens = data.get("usage", {}).get("total_tokens", len(content.split()))
        return RouteResult(provider=AIProvider.GROQ, content=content, tokens_used=tokens)

    def _call_gemini(self, prompt: str, system: str, max_tokens: int) -> RouteResult:
        """Call Google Gemini API."""
        import urllib.request

        if not self.config.gemini_api_key:
            raise ValueError("GEMINI_API_KEY not configured")

        full_prompt = f"{system}\n\n{prompt}" if system else prompt
        payload = json.dumps({
            "contents": [{"parts": [{"text": full_prompt}]}],
            "generationConfig": {"maxOutputTokens": max_tokens},
        }).encode()

        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.config.gemini_model}:generateContent"
            f"?key={self.config.gemini_api_key}"
        )
        req = urllib.request.Request(
            url, data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=self.config.request_timeout) as resp:
            data = json.loads(resp.read())

        content = data["candidates"][0]["content"]["parts"][0]["text"]
        tokens = data.get("usageMetadata", {}).get("totalTokenCount", len(content.split()))
        return RouteResult(provider=AIProvider.GEMINI, content=content, tokens_used=tokens)

    def _call_vertex(self, prompt: str, system: str, max_tokens: int) -> RouteResult:
        """Call Google Vertex AI (uses Application Default Credentials)."""
        import urllib.request

        if not self.config.vertex_project:
            raise ValueError("VERTEX_PROJECT not configured")

        # Obtain access token from metadata server or ADC
        token = self._get_vertex_token()

        full_prompt = f"{system}\n\n{prompt}" if system else prompt
        payload = json.dumps({
            "contents": [{"role": "user", "parts": [{"text": full_prompt}]}],
            "generationConfig": {"maxOutputTokens": max_tokens},
        }).encode()

        url = (
            f"https://{self.config.vertex_location}-aiplatform.googleapis.com/v1/"
            f"projects/{self.config.vertex_project}/locations/{self.config.vertex_location}/"
            f"publishers/google/models/{self.config.vertex_model}:generateContent"
        )
        req = urllib.request.Request(
            url, data=payload,
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=self.config.request_timeout) as resp:
            data = json.loads(resp.read())

        content = data["candidates"][0]["content"]["parts"][0]["text"]
        tokens = data.get("usageMetadata", {}).get("totalTokenCount", len(content.split()))
        return RouteResult(provider=AIProvider.VERTEX, content=content, tokens_used=tokens)

    def _call_openai(self, prompt: str, system: str, max_tokens: int) -> RouteResult:
        """Call OpenAI API (ChatGPT)."""
        import urllib.request

        if not self.config.openai_api_key:
            raise ValueError("OPENAI_API_KEY not configured")

        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})

        payload = json.dumps({
            "model": self.config.openai_model,
            "messages": messages,
            "max_tokens": max_tokens,
        }).encode()

        req = urllib.request.Request(
            "https://api.openai.com/v1/chat/completions",
            data=payload,
            headers={
                "Authorization": f"Bearer {self.config.openai_api_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=self.config.request_timeout) as resp:
            data = json.loads(resp.read())

        content = data["choices"][0]["message"]["content"]
        tokens = data.get("usage", {}).get("total_tokens", len(content.split()))
        return RouteResult(provider=AIProvider.OPENAI, content=content, tokens_used=tokens)

    # ── Health & Availability ─────────────────────────────────

    def _is_available(self, provider: AIProvider) -> bool:
        """Return True if the provider is healthy and not rate-limited."""
        h = self.health[provider]
        if h.rate_limited:
            return False
        if h.consecutive_failures >= self.config.max_retries:
            return False
        # Check token budget
        if h.tokens_used_today >= self.config.token_budget_per_day:
            log.warning(f"[AIRouter] {provider.value} over daily token budget")
            return False
        return True

    def _probe_provider(self, provider: AIProvider) -> bool:
        """Lightweight health probe (does not count against token budget)."""
        try:
            if provider == AIProvider.OLLAMA:
                import urllib.request
                req = urllib.request.Request(
                    f"{self.config.ollama_base_url}/api/tags",
                    headers={},
                    method="GET",
                )
                with urllib.request.urlopen(req, timeout=5):
                    return True
            elif provider == AIProvider.GROQ:
                return bool(self.config.groq_api_key)
            elif provider == AIProvider.GEMINI:
                return bool(self.config.gemini_api_key)
            elif provider == AIProvider.VERTEX:
                return bool(self.config.vertex_project)
            elif provider == AIProvider.OPENAI:
                return bool(self.config.openai_api_key)
        except Exception:
            pass
        return False

    def _get_vertex_token(self) -> str:
        """Fetch a Vertex AI access token using the GCE metadata server."""
        import urllib.request
        try:
            req = urllib.request.Request(
                "http://metadata.google.internal/computeMetadata/v1/instance/service-accounts/default/token",
                headers={"Metadata-Flavor": "Google"},
                method="GET",
            )
            with urllib.request.urlopen(req, timeout=5) as resp:
                return json.loads(resp.read())["access_token"]
        except Exception:
            return os.environ.get("VERTEX_ACCESS_TOKEN", "")

    # ── Recording ─────────────────────────────────────────────

    def _record_success(self, provider: AIProvider, tokens: int) -> None:
        h = self.health[provider]
        h.healthy = True
        h.consecutive_failures = 0
        h.tokens_used_today += tokens
        h.last_check = datetime.now(timezone.utc).isoformat()

    def _record_failure(self, provider: AIProvider, error: str) -> None:
        h = self.health[provider]
        h.consecutive_failures += 1
        h.last_error = error[:500]
        h.last_check = datetime.now(timezone.utc).isoformat()
        # Mark rate-limited if error indicates it
        if "429" in error or "rate" in error.lower():
            h.rate_limited = True

    def _log_decision(
        self,
        decision_type: str,
        from_provider: AIProvider,
        to_provider: AIProvider,
        idea_id: str,
        latency_ms: float = 0.0,
        error: str = "",
    ) -> None:
        self._decision_log.append({
            "ts": datetime.now(timezone.utc).isoformat(),
            "type": decision_type,
            "from": from_provider.value,
            "to": to_provider.value,
            "idea_id": idea_id,
            "latency_ms": latency_ms,
            "error": error,
        })
        # Cap in-memory log at 1000 entries
        if len(self._decision_log) > 1000:
            self._decision_log = self._decision_log[-1000:]


# ─────────────────────────────────────────────────────────────
# Module-level convenience instance
# ─────────────────────────────────────────────────────────────
_default_router: Optional[AIRouter] = None


def get_router(config: Optional[RouterConfig] = None) -> AIRouter:
    """Return the module-level singleton router, creating it if needed."""
    global _default_router
    if _default_router is None:
        _default_router = AIRouter(config)
    return _default_router


# ─────────────────────────────────────────────────────────────
# CLI entry-point for GitHub Actions steps
# ─────────────────────────────────────────────────────────────
def _cli_main() -> None:
    import argparse

    parser = argparse.ArgumentParser(description="Infinity AI Router CLI")
    sub = parser.add_subparsers(dest="cmd")

    health_cmd = sub.add_parser("health", help="Run provider health checks")
    health_cmd.add_argument("--json", action="store_true")

    complete_cmd = sub.add_parser("complete", help="Route a completion request")
    complete_cmd.add_argument("--prompt", required=True)
    complete_cmd.add_argument("--system", default="")
    complete_cmd.add_argument("--provider", choices=[p.value for p in AIProvider], default=None)
    complete_cmd.add_argument("--max-tokens", type=int, default=1024)

    args = parser.parse_args()
    router = get_router()

    if args.cmd == "health":
        results = router.health_check()
        report = router.get_health_report()
        if args.json:
            print(json.dumps(report, indent=2))
        else:
            for p, healthy in results.items():
                print(f"  {p.value:10s} {'✅ healthy' if healthy else '❌ unavailable'}")

    elif args.cmd == "complete":
        provider = AIProvider(args.provider) if args.provider else None
        result = router.complete(
            prompt=args.prompt,
            system=args.system,
            max_tokens=args.max_tokens,
            require_provider=provider,
        )
        if result.success:
            print(result.content)
        else:
            print(f"ERROR: {result.error}", flush=True)
            raise SystemExit(1)

    else:
        parser.print_help()


if __name__ == "__main__":
    _cli_main()
