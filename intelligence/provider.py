"""Modular AI provider boundary (EUR 0/month local-first governance).

Google AI Pro powers interactive Antigravity workflows and does NOT provide
unlimited standalone Gemini API calls. No paid API is enabled by default.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class ProviderStatus:
    """Read-only capability and billing posture for an AI provider."""

    name: str
    configured: bool
    requires_external_api_key: bool
    paid_billing_enabled: bool
    note: str


class AIProvider(Protocol):
    """Replaceable interface for niche research, scripting, and semantic analysis."""

    def status(self) -> ProviderStatus:
        """Report provider readiness without exposing credentials."""
        ...


class ManualAntigravityProvider:
    """Default zero-cost mode: semantic analysis performed via interactive Antigravity."""

    def status(self) -> ProviderStatus:
        return ProviderStatus(
            name="manual_antigravity",
            configured=True,
            requires_external_api_key=False,
            paid_billing_enabled=False,
            note="Uses interactive Antigravity workflows (EUR 0 extra cost; no standalone API billing).",
        )


class GeminiAdapterBoundary:
    """Optional opt-in Gemini API interface; never activates billing or exposes keys."""

    def __init__(self, api_key: str = "") -> None:
        self._has_key = bool(api_key.strip())

    def status(self) -> ProviderStatus:
        return ProviderStatus(
            name="gemini_api_adapter",
            configured=self._has_key,
            requires_external_api_key=True,
            paid_billing_enabled=False,
            note=(
                "Opt-in API key present in environment (verify free-tier limits; no billing enabled)."
                if self._has_key
                else "Not configured. Google AI Pro does not include unlimited standalone Gemini API quota."
            ),
        )


def get_ai_provider(provider_name: str, gemini_api_key: str = "") -> AIProvider:
    """Resolve the configured AI provider safely."""
    if provider_name == "gemini":
        return GeminiAdapterBoundary(api_key=gemini_api_key)
    return ManualAntigravityProvider()
