"""
Cliente HTTP para consumo da API interna do Medidados.

Mantém a mesma interface pública de `src/services/database.py`
(`test_connection`, `list_medidor_tables`, `get_medidor_serial_map`, `fetch_medidor_data`),
permitindo que o cliente desktop opere sem conexão direta ao Oracle.
"""
from __future__ import annotations

import logging
import os
from dataclasses import dataclass
from typing import Any, Optional

import httpx
import pandas as pd
from dotenv import load_dotenv

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ApiConfig:
    """Configurações de conexão com a API interna do Medidados."""

    base_url: str
    api_key: str = ""
    timeout: float = 30.0

    @classmethod
    def from_env(cls) -> ApiConfig:
        """Carrega `MEDIDADOS_API_URL` e `MEDIDADOS_API_KEY` do `.env` / ambiente."""
        load_dotenv()
        base_url = os.getenv("MEDIDADOS_API_URL", "").strip().rstrip("/")
        if not base_url:
            raise ValueError(
                "Variável de ambiente obrigatória ausente no .env: MEDIDADOS_API_URL"
            )
        api_key = os.getenv("MEDIDADOS_API_KEY", "").strip()
        timeout = float(os.getenv("MEDIDADOS_API_TIMEOUT", "30.0"))
        return cls(base_url=base_url, api_key=api_key, timeout=timeout)

    @property
    def headers(self) -> dict[str, str]:
        """Retorna os headers HTTP padrão (incluindo `X-API-Key` se configurado)."""
        if self.api_key:
            return {"X-API-Key": self.api_key}
        return {}


def _build_client(cfg: ApiConfig) -> httpx.Client:
    return httpx.Client(base_url=cfg.base_url, headers=cfg.headers, timeout=cfg.timeout)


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
        resp = client.get(f"/medidores/{table_name}/dados", params=params)
        if resp.status_code == 404:
            detail = resp.json().get("detail", f"Tabela '{table_name}' não encontrada.")
            raise ValueError(detail)
        resp.raise_for_status()
        payload = resp.json()

    colunas = payload.get("colunas", [])
    dados = payload.get("dados", [])
    df = pd.DataFrame(dados, columns=colunas if colunas else None)
    if "E3TIMESTAMP" in df.columns and not df.empty:
        df["E3TIMESTAMP"] = pd.to_datetime(df["E3TIMESTAMP"], errors="coerce")
    return df
