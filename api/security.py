"""Autenticação via header X-API-Key para uso interno (fail-closed + rotação de chaves)."""
from __future__ import annotations

import logging
import os
import secrets
from typing import Optional

from fastapi import Header, HTTPException, status

logger = logging.getLogger(__name__)


def _load_allowed_keys() -> list[str]:
    """Carrega chaves válidas de `MEDIDADOS_API_KEYS` (separadas por vírgula) e `MEDIDADOS_API_KEY`."""
    keys: list[str] = []

    multi_raw = os.getenv("MEDIDADOS_API_KEYS", "")
    for item in multi_raw.split(","):
        cleaned = item.strip()
        if cleaned and cleaned not in keys:
            keys.append(cleaned)

    single = os.getenv("MEDIDADOS_API_KEY", "").strip()
    if single and single not in keys:
        keys.append(single)

    return keys


def _is_auth_bypass_allowed() -> bool:
    """Permite desativar autenticação apenas explicitamente em desenvolvimento."""
    return os.getenv("MEDIDADOS_ALLOW_NO_AUTH", "").strip().lower() in {"1", "true", "yes"}


def verify_api_key(x_api_key: Optional[str] = Header(default=None, alias="X-API-Key")) -> None:
    """Valida o header `X-API-Key` contra as chaves configuradas no servidor."""
    allowed_keys = _load_allowed_keys()

    if not allowed_keys:
        if _is_auth_bypass_allowed():
            return
        logger.error(
            "Nenhuma chave de API configurada (MEDIDADOS_API_KEY / MEDIDADOS_API_KEYS). "
            "Acesso bloqueado por segurança (fail-closed)."
        )
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="API sem chave de autenticação configurada no servidor.",
        )

    if not x_api_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Chave de API inválida ou ausente.",
        )

    provided = x_api_key.strip()
    valid = False
    for expected_key in allowed_keys:
        if secrets.compare_digest(provided, expected_key):
            valid = True

    if not valid:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Chave de API inválida ou ausente.",
        )
