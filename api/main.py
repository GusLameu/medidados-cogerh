"""Aplicação FastAPI interna do Medidados."""
from __future__ import annotations

import logging
import os
import threading
import time
from typing import Optional, Tuple

from dotenv import load_dotenv
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from api import config, rate_limit
from api.routers.medidores import router as medidores_router
from api.schemas import HealthResponse, LivenessResponse
from src.services.database import test_connection

load_dotenv()

logger = logging.getLogger(__name__)

_docs_enabled = config.enable_docs()
app = FastAPI(
    title="Medidados API",
    description="API interna para consulta de dados de medidores no Oracle (ELIPSECONSULTA).",
    version="1.0.0",
    docs_url="/docs" if _docs_enabled else None,
    redoc_url="/redoc" if _docs_enabled else None,
    openapi_url="/openapi.json" if _docs_enabled else None,
)

cors_origins_raw = os.getenv("MEDIDADOS_CORS_ORIGINS", "").strip()
cors_origins = [o.strip() for o in cors_origins_raw.split(",") if o.strip()]

if cors_origins:
    allow_credentials = "*" not in cors_origins
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cors_origins,
        allow_credentials=allow_credentials,
        allow_methods=["GET"],
        allow_headers=["X-API-Key", "Content-Type"],
    )


def _apply_security_headers(response) -> None:
    """Aplica cabeçalhos de segurança e evita cache de respostas da API."""
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    response.headers.setdefault("Cache-Control", "no-store")


@app.middleware("http")
async def rate_limit_and_security_headers(request: Request, call_next):
    """Aplica rate limit por IP e cabeçalhos de segurança em todas as respostas."""
    if request.method != "OPTIONS":
        limiters = rate_limit.get_limiters()
        if limiters is not None:
            client_ip = request.client.host if request.client else "unknown"
            retry_after = limiters.check(request.url.path, client_ip)
            if retry_after is not None:
                response = JSONResponse(
                    status_code=429,
                    content={"detail": "Muitas requisições. Tente novamente em instantes."},
                    headers={"Retry-After": str(retry_after)},
                )
                _apply_security_headers(response)
                return response

    response = await call_next(request)
    _apply_security_headers(response)
    return response


app.include_router(medidores_router)

_health_lock = threading.Lock()
_health_cache: Optional[Tuple[float, bool, float]] = None


def clear_health_cache() -> None:
    """Limpa o cache do health check (usado em testes)."""
    global _health_cache
    with _health_lock:
        _health_cache = None


def _oracle_is_healthy() -> bool:
    """Consulta o Oracle com cache curto para evitar amplificação de carga no `/health`."""
    global _health_cache

    ttl = config.health_cache_seconds()
    if ttl <= 0:
        return test_connection()

    now = time.monotonic()
    with _health_lock:
        if _health_cache is not None:
            cached_at, cached_ok, cached_ttl = _health_cache
            if cached_ttl == ttl and (now - cached_at) < ttl:
                return cached_ok

        oracle_ok = test_connection()
        _health_cache = (time.monotonic(), oracle_ok, ttl)
        return oracle_ok


@app.get("/health", response_model=HealthResponse, tags=["health"])
def health_check() -> HealthResponse:
    """Verifica o status da API e a conectividade com o Oracle (resultado com cache curto)."""
    oracle_ok = _oracle_is_healthy()
    return HealthResponse(
        status="ok" if oracle_ok else "degraded",
        oracle=oracle_ok,
    )


@app.get("/health/live", response_model=LivenessResponse, tags=["health"])
def health_live() -> LivenessResponse:
    """Verificação leve de liveness, sem acesso ao Oracle."""
    return LivenessResponse(status="ok")
