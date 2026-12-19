"""Reusable confirmation and escalation event handlers (callback, logger, webhook)."""

from __future__ import annotations

import logging
from collections.abc import Callable

from careloop_distress.contracts.events import ConfirmationRequest, EscalationEvent
from careloop_distress.escalation.interface import ConfirmationHandler, EscalationHandler

logger = logging.getLogger(__name__)


class LoggingEventHandler(ConfirmationHandler, EscalationHandler):
    """Default handler that logs structured JSON payloads for local demos and debugging."""

    def __init__(self, *, printer: Callable[[str], None] | None = None) -> None:
        self._printer = printer

    def _emit(self, label: str, payload: str) -> None:
        logger.warning("%s: %s", label, payload)
        if self._printer is not None:
            self._printer(payload)

    def on_confirmation_requested(self, event: ConfirmationRequest) -> None:
        self._emit("CONFIRMATION_REQUESTED", event.to_json_payload())

    def on_escalation_triggered(self, event: EscalationEvent) -> None:
        self._emit("ESCALATION_TRIGGERED", event.to_json_payload())


class CallbackEventHandler(ConfirmationHandler, EscalationHandler):
    """Wraps user-supplied Python callbacks for easy host application wiring."""

    def __init__(
        self,
        *,
        on_confirmation: Callable[[ConfirmationRequest], None] | None = None,
        on_escalation: Callable[[EscalationEvent], None] | None = None,
    ) -> None:
        self._on_confirmation = on_confirmation
        self._on_escalation = on_escalation

    def on_confirmation_requested(self, event: ConfirmationRequest) -> None:
        if self._on_confirmation is not None:
            self._on_confirmation(event)

    def on_escalation_triggered(self, event: EscalationEvent) -> None:
        if self._on_escalation is not None:
            self._on_escalation(event)


class WebhookEscalationHandler(ConfirmationHandler, EscalationHandler):
    """Posts JSON event payloads to an external HTTP endpoint (requires ``httpx``)."""

    def __init__(self, webhook_url: str, *, timeout_seconds: float = 5.0) -> None:
        if not webhook_url:
            raise ValueError("webhook_url must be a non-empty URL.")
        self.webhook_url = webhook_url
        self.timeout_seconds = timeout_seconds

    def _post(self, payload: str) -> None:
        try:
            import httpx  # type: ignore[import-not-found]
        except ImportError as exc:
            raise ImportError(
                "httpx is not installed. Install with: "
                "pip install -e './distress-detection[webhook]'"
            ) from exc

        try:
            response = httpx.post(
                self.webhook_url,
                content=payload,
                headers={"Content-Type": "application/json"},
                timeout=self.timeout_seconds,
            )
            response.raise_for_status()
        except Exception:
            logger.exception("Failed to deliver distress event webhook to %s", self.webhook_url)

    def on_confirmation_requested(self, event: ConfirmationRequest) -> None:
        self._post(event.to_json_payload())

    def on_escalation_triggered(self, event: EscalationEvent) -> None:
        self._post(event.to_json_payload())
