"""Free-first provider governance.

The rule is small on purpose: a render may use a provider from the local/free
lists whenever it is available, and may never use a paid one unless the caller
passed an explicit override that names the provider. Every refusal is returned
as data, so the pipeline can report it instead of failing silently or spending.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable

import yaml

from ..paths import PROVIDER_POLICY


@dataclass(frozen=True)
class PolicyDecision:
    provider: str
    allowed: bool
    reason: str

    def to_dict(self) -> dict[str, Any]:
        return {"provider": self.provider, "allowed": self.allowed, "reason": self.reason}


def load_policy(path: Path | None = None) -> dict[str, Any]:
    policy_path = path or PROVIDER_POLICY
    with open(policy_path, encoding="utf-8") as handle:
        data = yaml.safe_load(handle) or {}
    data.setdefault("free_local", [])
    data.setdefault("paid", [])
    data.setdefault("rules", {})
    return data


class FreeFirstPolicy:
    """Decide which providers a production is allowed to touch."""

    def __init__(self, policy: dict[str, Any] | None = None) -> None:
        self.policy = policy or load_policy()
        self.free = {item["id"]: item for item in self.policy["free_local"]}
        self.paid = {item["id"]: item for item in self.policy["paid"]}

    # -- availability -----------------------------------------------------

    def is_known(self, provider: str) -> bool:
        return provider in self.free or provider in self.paid

    def requires_key(self, provider: str) -> str | None:
        item = self.free.get(provider) or self.paid.get(provider) or {}
        return item.get("requires_key")

    def missing_key(self, provider: str) -> str | None:
        """Return the env var name that is missing, if one is required."""
        import os

        key = self.requires_key(provider)
        if not key:
            return None
        return None if os.environ.get(key, "").strip() else key

    # -- decisions --------------------------------------------------------

    def check(self, provider: str, *, override: Iterable[str] = ()) -> PolicyDecision:
        overrides = {name.strip() for name in override}
        if provider in self.paid:
            if provider in overrides:
                return PolicyDecision(
                    provider=provider,
                    allowed=True,
                    reason="explicit override recorded by the caller",
                )
            return PolicyDecision(
                provider=provider,
                allowed=False,
                reason="paid provider; AIOF never selects paid providers automatically",
            )
        if provider in self.free:
            missing = self.missing_key(provider)
            if missing:
                return PolicyDecision(
                    provider=provider,
                    allowed=False,
                    reason=f"free provider needs {missing} in the environment",
                )
            return PolicyDecision(provider=provider, allowed=True, reason="free/local provider")
        return PolicyDecision(provider=provider, allowed=False, reason="unknown provider")

    def allowed(self, provider: str, *, override: Iterable[str] = ()) -> bool:
        return self.check(provider, override=override).allowed

    def require(self, provider: str, *, override: Iterable[str] = ()) -> None:
        decision = self.check(provider, override=override)
        if not decision.allowed:
            raise PermissionError(f"{provider}: {decision.reason}")

    def free_providers(self, capability: str | None = None) -> list[dict[str, Any]]:
        items = list(self.free.values())
        if capability:
            items = [item for item in items if capability in item.get("capability", [])]
        return items

    def report(self) -> dict[str, Any]:
        return {
            "default_policy": self.policy.get("default_policy", "free_only"),
            "free_local": [
                {
                    "id": item["id"],
                    "capability": item.get("capability", []),
                    "needs_key": item.get("requires_key"),
                    "key_present": not self.missing_key(item["id"]) if item.get("requires_key") else True,
                }
                for item in self.free.values()
            ],
            "paid_disabled": sorted(self.paid),
            "rules": self.policy.get("rules", {}),
        }
