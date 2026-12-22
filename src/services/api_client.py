"""
Cliente HTTP para consumo da API interna do Medidados.

Mantém a mesma interface pública de `src/services/database.py`
(`test_connection`, `list_medidor_tables`, `get_medidor_serial_map`, `fetch_medidor_data`),
permitindo que o cliente desktop opere sem conexão direta ao Oracle.
"""
from __future__ import annotations

import logging
import math
import os
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional
from urllib.parse import quote, urlparse

import httpx
import pandas as pd
from dotenv import load_dotenv

logger = logging.getLogger(__name__)

_LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}


def _env_file_path() -> Path:
    """Retorna o ``.env`` do cliente (ao lado do executável quando empacotado)."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent / ".env"
    return Path(__file__).resolve().parents[2] / ".env"


@dataclass(frozen=True)
class ApiConfig:
    """Configurações de conexão com a API interna do Medidados."""

    base_url: str
    api_key: str = ""
    timeout: float = 30.0

    def __post_init__(self) -> None:
        """Valida URL, transporte seguro e timeout da API."""
        cleaned = (self.base_url or "").strip().rstrip("/")
        parsed = urlparse(cleaned)
        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            raise ValueError("MEDIDADOS_API_URL deve ser uma URL válida (http/https).")
        if parsed.username or parsed.password:
            raise ValueError("MEDIDADOS_API_URL não deve conter credenciais embutidas.")
        host = (parsed.hostname or "").lower()
        if parsed.scheme == "http" and host not in _LOCAL_HOSTS:
            raise ValueError("MEDIDADOS_API_URL deve usar HTTPS fora de localhost.")
        if not math.isfinite(self.timeout) or self.timeout <= 0:
            raise ValueError("MEDIDADOS_API_TIMEOUT deve ser um número maior que zero.")
        object.__setattr__(self, "base_url", cleaned)

    @classmethod
    def from_env(cls) -> ApiConfig:
        """Carrega `MEDIDADOS_API_URL` e `MEDIDADOS_API_KEY` do `.env` / ambiente."""
        load_dotenv(dotenv_path=_env_file_path())
        base_url = os.getenv("MEDIDADOS_API_URL", "").strip().rstrip("/")
        if not base_url:
            raise ValueError(
                "Variável de ambiente obrigatória ausente no .env: MEDIDADOS_API_URL"
            )
        api_key = os.getenv("MEDIDADOS_API_KEY", "").strip()
        timeout_raw = os.getenv("MEDIDADOS_API_TIMEOUT", "30.0").strip() or "30.0"
        try:
            timeout = float(timeout_raw)
        except ValueError as exc:
            raise ValueError("MEDIDADOS_API_TIMEOUT deve ser numérico.") from exc
        return cls(base_url=base_url, api_key=api_key, timeout=timeout)

    @property
    def headers(self) -> dict[str, str]:
        """Retorna os headers HTTP padrão (incluindo `X-API-Key` se configurado)."""
        if self.api_key:
            return {"X-API-Key": self.api_key}
        return {}


def _build_client(cfg: ApiConfig) -> httpx.Client:
    return httpx.Client(
        base_url=cfg.base_url,
        headers=cfg.headers,
        timeout=cfg.timeout,
        follow_redirects=False,
    )


def test_connection(config: Optional[ApiConfig] = None) -> bool:
    """Testa a conectividade com a API interna e o banco Oracle."""
    try:
        cfg = config or ApiConfig.from_env()
        with _build_client(cfg) as client:
            resp = client.get("/health")
            resp.raise_for_status()
            data = resp.json()
            return bool(data.get("oracle", False))
    except Exception as exc:
        logger.error("Falha ao testar conexão com a API Medidados: %s", exc)
        return False


def list_medidor_tables(
    schema: Optional[str] = None,
    config: Optional[ApiConfig] = None,
) -> list[str]:
    """Lista todas as tabelas de medidores disponíveis via API."""
    cfg = config or ApiConfig.from_env()
    with _build_client(cfg) as client:
        resp = client.get("/medidores/tabelas")
        resp.raise_for_status()
        return list(resp.json().get("tabelas", []))


def get_medidor_serial_map(
    schema: Optional[str] = None,
    config: Optional[ApiConfig] = None,
) -> dict[str, str]:
    """Retorna o mapeamento `NUMEROSERIE_ATUAL -> TABLE_NAME` via API."""
    cfg = config or ApiConfig.from_env()
    with _build_client(cfg) as client:
        resp = client.get("/medidores/seriais")
        resp.raise_for_status()
        return dict(resp.json().get("seriais", {}))


def fetch_medidor_data(
    table_name: str,
    schema: Optional[str] = None,
    limit: Optional[int] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    config: Optional[ApiConfig] = None,
) -> pd.DataFrame:
    """Busca os dados de leitura de um medidor específico via API como DataFrame."""
    cfg = config or ApiConfig.from_env()
    params: dict[str, Any] = {}
    if start_date and start_date.strip():
        params["data_inicio"] = start_date.strip()
    if end_date and end_date.strip():
        params["data_fim"] = end_date.strip()
    if limit is not None and limit > 0:
        params["limit"] = int(limit)

    with _build_client(cfg) as client:
        encoded_table = quote(table_name, safe="")
        resp = client.get(f"/medidores/{encoded_table}/dados", params=params)
        if resp.status_code == 404:
            detail = resp.json().get("detail", f"Tabela '{table_name}' não encontrada.")
            raise ValueError(detail)
        if resp.status_code in (401, 403):
            raise PermissionError("Chave de API inválida ou sem permissão.")
        if resp.status_code == 429:
            raise RuntimeError(
                "Limite de requisições da API excedido. Tente novamente em instantes."
            )
        resp.raise_for_status()
        payload = resp.json()

    colunas = payload.get("colunas", [])
    dados = payload.get("dados", [])
    df = pd.DataFrame(dados, columns=colunas if colunas else None)
    if "E3TIMESTAMP" in df.columns and not df.empty:
        df["E3TIMESTAMP"] = pd.to_datetime(df["E3TIMESTAMP"], errors="coerce")
    return df
