"""Endpoints de consulta aos medidores no Oracle."""
from __future__ import annotations

import logging
import uuid
from datetime import datetime
from typing import Any, Optional

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status

from api import config
from api.schemas import MedidorDataResponse, SerialMapResponse, TablesResponse
from api.security import verify_api_key
from src.services.database import (
    fetch_medidor_data,
    get_medidor_serial_map,
    list_medidor_tables,
)

logger = logging.getLogger(__name__)

_HTTP_422 = getattr(status, "HTTP_422_UNPROCESSABLE_CONTENT", 422)

router = APIRouter(
    prefix="/medidores",
    tags=["medidores"],
    dependencies=[Depends(verify_api_key)],
)


def _validate_date(value: Optional[str], param_name: str) -> Optional[str]:
    """Valida formato DD/MM/YYYY quando informado."""
    if value is None or not value.strip():
        return None
    cleaned = value.strip()
    try:
        datetime.strptime(cleaned, "%d/%m/%Y")
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Parâmetro '{param_name}' deve estar no formato DD/MM/YYYY.",
        ) from exc
    return cleaned


def _validate_date_range(start_date: Optional[str], end_date: Optional[str]) -> None:
    """Valida ordem e amplitude máxima do período consultado."""
    if not start_date or not end_date:
        return

    start_dt = datetime.strptime(start_date, "%d/%m/%Y")
    end_dt = datetime.strptime(end_date, "%d/%m/%Y")

    if start_dt > end_dt:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Parâmetro 'data_inicio' deve ser anterior ou igual a 'data_fim'.",
        )

    max_days = config.max_date_range_days()
    if (end_dt - start_dt).days + 1 > max_days:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Período máximo permitido é de {max_days} dias.",
        )


def _resolve_limit(limit: Optional[int]) -> int:
    """Aplica limite padrão e garante o teto máximo configurado."""
    max_limit = config.max_limit()
    effective_limit = limit if limit is not None else config.default_limit()
    if effective_limit > max_limit:
        raise HTTPException(
            status_code=_HTTP_422,
            detail=f"Parâmetro 'limit' deve ser menor ou igual a {max_limit}.",
        )
    return effective_limit


def _internal_error(operation: str, exc: Exception, ip: str, **context: Any) -> HTTPException:
    """Registra o erro completo no servidor e devolve apenas um código de referência ao cliente."""
    error_id = uuid.uuid4().hex[:12]
    logger.error(
        "Erro interno [%s] ao %s ip=%s contexto=%s: %s",
        error_id,
        operation,
        ip,
        context,
        exc,
        exc_info=True,
    )
    return HTTPException(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        detail=f"Erro interno ao {operation}. Código de referência: {error_id}.",
    )


def _dataframe_to_records(df: pd.DataFrame) -> list[dict]:
    """Converte DataFrame para lista de dicionários serializáveis em JSON."""
    if df.empty:
        return []
    df_clean = df.copy()
    for col in df_clean.columns:
        if pd.api.types.is_datetime64_any_dtype(df_clean[col]):
            df_clean[col] = df_clean[col].dt.strftime("%Y-%m-%dT%H:%M:%S")
    df_clean = df_clean.where(pd.notna(df_clean), None)
    return df_clean.to_dict(orient="records")


def _client_ip(request: Request) -> str:
    """Obtém o IP de origem da requisição para auditoria."""
    return request.client.host if request.client else "unknown"


@router.get("/tabelas", response_model=TablesResponse)
def get_tabelas(request: Request) -> TablesResponse:
    """Lista todas as tabelas de medidores disponíveis no Oracle."""
    ip = _client_ip(request)
    try:
        tabelas = list_medidor_tables()
        logger.info("AUDIT GET /medidores/tabelas ip=%s total=%d", ip, len(tabelas))
        return TablesResponse(tabelas=tabelas, total=len(tabelas))
    except Exception as exc:
        raise _internal_error("listar tabelas de medidores", exc, ip) from exc


@router.get("/seriais", response_model=SerialMapResponse)
def get_seriais(request: Request) -> SerialMapResponse:
    """Retorna o mapeamento NUMEROSERIE_ATUAL -> TABLE_NAME."""
    ip = _client_ip(request)
    try:
        seriais = get_medidor_serial_map()
        logger.info("AUDIT GET /medidores/seriais ip=%s total=%d", ip, len(seriais))
        return SerialMapResponse(seriais=seriais, total=len(seriais))
    except Exception as exc:
        raise _internal_error("consultar mapa de seriais", exc, ip) from exc


@router.get("/{medidor}/dados", response_model=MedidorDataResponse)
def get_medidor_dados(
    request: Request,
    medidor: str,
    data_inicio: Optional[str] = Query(default=None, description="Data inicial (DD/MM/YYYY)"),
    data_fim: Optional[str] = Query(default=None, description="Data final (DD/MM/YYYY)"),
    limit: Optional[int] = Query(default=None, ge=1, description="Limite opcional de linhas"),
) -> MedidorDataResponse:
    """Consulta os dados de leitura de um medidor por período."""
    ip = _client_ip(request)
    start_date = _validate_date(data_inicio, "data_inicio")
    end_date = _validate_date(data_fim, "data_fim")
    _validate_date_range(start_date, end_date)
    effective_limit = _resolve_limit(limit)

    try:
        df = fetch_medidor_data(
            table_name=medidor,
            limit=effective_limit,
            start_date=start_date,
            end_date=end_date,
        )
    except ValueError as exc:
        logger.info(
            "AUDIT GET /medidores/%s/dados ip=%s status=404 inicio=%s fim=%s limit=%s",
            medidor,
            ip,
            start_date,
            end_date,
            effective_limit,
        )
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except Exception as exc:
        raise _internal_error(
            "consultar dados do medidor",
            exc,
            ip,
            medidor=medidor,
            inicio=start_date,
            fim=end_date,
            limit=effective_limit,
        ) from exc

    records = _dataframe_to_records(df)
    logger.info(
        "AUDIT GET /medidores/%s/dados ip=%s status=200 inicio=%s fim=%s limit=%s total=%d",
        medidor,
        ip,
        start_date,
        end_date,
        effective_limit,
        len(records),
    )
    return MedidorDataResponse(
        medidor=medidor,
        colunas=list(df.columns),
        dados=records,
        total=len(records),
    )
