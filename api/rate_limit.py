"""Rate limit em memória (por IP) para proteger a API interna."""
from __future__ import annotations

import math
import threading
import time
from collections import deque
from typing import Deque, Dict, Optional, Tuple

from api.config import RateLimitSettings, rate_limit_settings

_MAX_TRACKED_KEYS = 10_000


class InMemoryRateLimiter:
    """Janela deslizante em memória, thread-safe."""

    def __init__(self, max_requests: int, window_seconds: float, max_keys: int = _MAX_TRACKED_KEYS) -> None:
        self._max_requests = max_requests
        self._window_seconds = window_seconds
        self._max_keys = max_keys
        self._hits: Dict[str, Deque[float]] = {}
        self._lock = threading.Lock()

    def allow(self, key: str, now: Optional[float] = None) -> Tuple[bool, int]:
        """Registra a requisição e retorna `(permitido, retry_after_segundos)`."""
        current = time.monotonic() if now is None else now
        cutoff = current - self._window_seconds

        with self._lock:
            self._purge_expired(cutoff)

            bucket = self._hits.get(key)
            if bucket is None:
                bucket = deque()
                self._hits[key] = bucket

            while bucket and bucket[0] <= cutoff:
                bucket.popleft()

            if len(bucket) >= self._max_requests:
                retry_after = max(1, math.ceil(bucket[0] + self._window_seconds - current))
                return False, retry_after

            bucket.append(current)
            return True, 0

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()

    def _purge_expired(self, cutoff: float) -> None:
        if len(self._hits) < self._max_keys:
            return
        expired = [
            key
            for key, bucket in self._hits.items()
            if not bucket or bucket[-1] <= cutoff
        ]
        for key in expired:
            del self._hits[key]
        while len(self._hits) >= self._max_keys:
            self._hits.pop(next(iter(self._hits)), None)


class RateLimiters:
    """Conjunto de limitadores: geral para a API e mais restrito para health checks."""

    def __init__(self, settings: RateLimitSettings) -> None:
        self.settings = settings
        self.general = InMemoryRateLimiter(settings.requests, settings.window_seconds)
        self.health = InMemoryRateLimiter(settings.health_requests, settings.window_seconds)

    def check(self, path: str, client_ip: str) -> Optional[int]:
        """Retorna `None` se permitido ou o número de segundos para retry (429)."""
        limiter = self.health if (path == "/health" or path.startswith("/health/")) else self.general
        allowed, retry_after = limiter.allow(client_ip or "unknown")
        return None if allowed else retry_after


_manager: Optional[RateLimiters] = None
_manager_settings: Optional[RateLimitSettings] = None
_manager_lock = threading.Lock()


def get_limiters() -> Optional[RateLimiters]:
    """Retorna os limitadores configurados ou `None` quando desabilitados."""
    global _manager, _manager_settings

    settings = rate_limit_settings()
    if not settings.enabled:
        return None

    if _manager is not None and _manager_settings == settings:
        return _manager

    with _manager_lock:
        if _manager is None or _manager_settings != settings:
            _manager = RateLimiters(settings)
            _manager_settings = settings
        return _manager


def reset() -> None:
    """Limpa o estado dos limitadores (usado em testes e mudanças de configuração)."""
    global _manager, _manager_settings
    with _manager_lock:
        _manager = None
        _manager_settings = None
