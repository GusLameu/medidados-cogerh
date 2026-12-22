"""Configurações de segurança e limites da API (lidas do ambiente)."""
from __future__ import annotations

import os
from dataclasses import dataclass

_TRUTHY = {"1", "true", "yes", "on"}


def _env_bool(name: str, default: bool = False) -> bool:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    return raw.strip().lower() in _TRUTHY


def _env_int(name: str, default: int, minimum: int = 1, maximum: int | None = None) -> int:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    try:
        value = int(raw.strip())
    except ValueError:
        return default
    if value < minimum:
        return default
    if maximum is not None and value > maximum:
        return maximum
    return value


def _env_float(name: str, default: float, minimum: float = 0.0, maximum: float | None = None) -> float:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    try:
        value = float(raw.strip())
    except ValueError:
        return default
    if value < minimum:
        return default
    if maximum is not None and value > maximum:
        return maximum
    return value


def max_limit() -> int:
    """Limite máximo de linhas por consulta (padrão: 100.000)."""
    return _env_int("MEDIDADOS_MAX_LIMIT", 100_000, minimum=1, maximum=1_000_000)


def default_limit() -> int:
    """Limite aplicado quando o cliente não informa `limit` (padrão: 50.000)."""
    value = _env_int("MEDIDADOS_DEFAULT_LIMIT", 50_000, minimum=1, maximum=1_000_000)
    return min(value, max_limit())


def max_date_range_days() -> int:
    """Período máximo permitido entre `data_inicio` e `data_fim` (padrão: 3660 dias)."""
    return _env_int("MEDIDADOS_MAX_DATE_RANGE_DAYS", 3660, minimum=1, maximum=36_500)


def enable_docs() -> bool:
    """Expõe `/docs`, `/redoc` e `/openapi.json` apenas quando habilitado explicitamente."""
    return _env_bool("MEDIDADOS_ENABLE_DOCS", default=False)


def health_cache_seconds() -> float:
    """Tempo de cache do resultado do Oracle no `/health` (padrão: 15s; 0 desativa)."""
    return _env_float("MEDIDADOS_HEALTH_CACHE_SECONDS", 15.0, minimum=0.0, maximum=300.0)


@dataclass(frozen=True)
class RateLimitSettings:
    enabled: bool
    requests: int
    health_requests: int
    window_seconds: float


def rate_limit_settings() -> RateLimitSettings:
    """Configuração do rate limit em memória por IP."""
    return RateLimitSettings(
        enabled=_env_bool("MEDIDADOS_RATE_LIMIT_ENABLED", default=True),
        requests=_env_int("MEDIDADOS_RATE_LIMIT_REQUESTS", 120, minimum=1, maximum=1_000_000),
        health_requests=_env_int("MEDIDADOS_HEALTH_RATE_LIMIT_REQUESTS", 30, minimum=1, maximum=1_000_000),
        window_seconds=_env_float("MEDIDADOS_RATE_LIMIT_WINDOW_SECONDS", 60.0, minimum=1.0, maximum=86_400.0),
    )
