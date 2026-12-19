"""Separate confirmation and escalation event interfaces for host app integration."""

from __future__ import annotations

from abc import ABC, abstractmethod

from careloop_distress.contracts.events import ConfirmationRequest, EscalationEvent


class ConfirmationHandler(ABC):
    """Receives stage-1 ``ConfirmationRequest`` events ('Are you okay?' prompt)."""

    @abstractmethod
    def on_confirmation_requested(self, event: ConfirmationRequest) -> None:
        """Handle a request to confirm possible elder distress."""


class EscalationHandler(ABC):
    """Receives stage-2 ``EscalationEvent`` events after confirmation, timeout, or high severity."""

    @abstractmethod
    def on_escalation_triggered(self, event: EscalationEvent) -> None:
        """Handle a confirmed or high-severity distress escalation event."""
