"""False-positive filtering helpers: silence gate, rolling window, and cooldown."""

from __future__ import annotations

from collections import deque


class SlidingWindowFilter:
    """Requires ``required_hits`` positive frames within the last ``window_size`` frames."""

    def __init__(self, window_size: int = 4, required_hits: int = 2) -> None:
        if window_size < 1:
            raise ValueError("window_size must be >= 1")
        if required_hits < 1 or required_hits > window_size:
            raise ValueError("required_hits must be between 1 and window_size")
        self.window_size = window_size
        self.required_hits = required_hits
        self._buffer: deque[bool] = deque(maxlen=window_size)

    def push(self, is_hit: bool) -> tuple[bool, int]:
        """Record a frame decision and return ``(triggered, current_hits)``."""
        self._buffer.append(is_hit)
        hits = sum(1 for item in self._buffer if item)
        return hits >= self.required_hits, hits

    def reset(self) -> None:
        """Clear accumulated history."""
        self._buffer.clear()


class CooldownFilter:
    """Suppresses repeated events within ``cooldown_seconds`` of the last emitted event."""

    def __init__(self, cooldown_seconds: float = 30.0) -> None:
        if cooldown_seconds < 0:
            raise ValueError("cooldown_seconds must be >= 0")
        self.cooldown_seconds = cooldown_seconds
        self._last_emitted_at: float | None = None

    def allow(self, timestamp_seconds: float) -> bool:
        """Return ``True`` if cooldown has elapsed since the previous emitted event."""
        if self._last_emitted_at is None:
            return True
        return (timestamp_seconds - self._last_emitted_at) >= self.cooldown_seconds

    def mark_emitted(self, timestamp_seconds: float) -> None:
        """Record that an event was emitted at ``timestamp_seconds``."""
        self._last_emitted_at = timestamp_seconds

    def reset(self) -> None:
        """Clear cooldown state."""
        self._last_emitted_at = None
