"""Autenticação simples via header X-API-Key para uso interno."""
from __future__ import annotations

import os
import secrets
from typing import Optional

from fastapi import Header, HTTPException, status


def verify_api_key(x_api_key: Optional[str] = Header(default=None, alias="X-API-Key")) -> None:
    """Valida o header `X-API-Key` contra `MEDIDADOS_API_KEY`."""
    expected_key = os.getenv("MEDIDADOS_API_KEY", "").strip()
    if not expected_key:
        return

    if not x_api_key or not secrets.compare_digest(x_api_key.strip(), expected_key):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Chave de API inválida ou ausente.",
        )
