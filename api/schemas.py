"""Schemas Pydantic da API interna do Medidados."""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    """Resposta do endpoint de verificação de saúde."""

    status: str = Field(..., examples=["ok"])
    oracle: bool = Field(..., description="Indica se a conexão com o Oracle está ativa.")


class LivenessResponse(BaseModel):
    """Resposta do endpoint leve de liveness (sem consulta ao Oracle)."""

    status: str = Field(..., examples=["ok"])


class TablesResponse(BaseModel):
    """Lista de tabelas de medidores disponíveis."""

    tabelas: list[str]
    total: int


class SerialMapResponse(BaseModel):
    """Mapa de número de série para nome da tabela do medidor."""

    seriais: dict[str, str]
    total: int


class MedidorDataResponse(BaseModel):
    """Dados de leitura de um medidor."""

    medidor: str
    colunas: list[str]
    dados: list[dict[str, Any]]
    total: int
