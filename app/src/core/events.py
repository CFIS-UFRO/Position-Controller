"""Synchronous event notification."""

import threading
from collections.abc import Callable

from src.core.logging import logger

# --------------------------------------------------------------------------------------------------
# Event
# --------------------------------------------------------------------------------------------------
class Event:
    """Minimal synchronous observer.

    Callbacks run in the thread that calls ``emit``, which may be a worker
    thread; subscribers must be thread-safe (a Qt ``Signal.emit`` is).
    """

    def __init__(self) -> None:
        self._callbacks: list[Callable[..., object]] = []
        self._lock = threading.Lock()

    def connect(self, callback: Callable[..., object]) -> None:
        """Subscribe a callback, ignoring duplicate subscriptions."""
        with self._lock:
            if callback not in self._callbacks:
                self._callbacks.append(callback)

    def disconnect(self, callback: Callable[..., object]) -> None:
        """Unsubscribe a callback if it is currently subscribed."""
        with self._lock:
            try:
                self._callbacks.remove(callback)
            except ValueError:
                pass

    def emit(self, *args: object) -> None:
        """Call every subscribed callback, logging failures without stopping delivery."""
        with self._lock:
            callbacks = self._callbacks.copy()
        for callback in callbacks:
            try:
                callback(*args)
            except Exception:
                logger.exception(f"Event callback failed: {callback!r}")
