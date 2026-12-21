"""Endpoints de consulta aos medidores no Oracle."""
from __future__ import annotations

import logging
from datetime import datetime
from typing import Optional

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status

from api.schemas import MedidorDataResponse, SerialMapResponse, TablesResponse
from api.security import verify_api_key
from src.services.database import (
    fetch_medidor_data,
    get_medidor_serial_map,
    list_medidor_tables,
)

logger = logging.getLogger(__name__)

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
        logger.exception("Erro ao listar tabelas de medidores (ip=%s).", ip)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erro ao consultar tabelas no Oracle: {exc}",
        ) from exc


@router.get("/seriais", response_model=SerialMapResponse)
def get_seriais(request: Request) -> SerialMapResponse:
    """Retorna o mapeamento NUMEROSERIE_ATUAL -> TABLE_NAME."""
    ip = _client_ip(request)
    try:
        seriais = get_medidor_serial_map()
        logger.info("AUDIT GET /medidores/seriais ip=%s total=%d", ip, len(seriais))
        return SerialMapResponse(seriais=seriais, total=len(seriais))
    except Exception as exc:
        logger.exception("Erro ao consultar mapa de seriais (ip=%s).", ip)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erro ao consultar seriais no Oracle: {exc}",
        ) from exc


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

    try:
        df = fetch_medidor_data(
            table_name=medidor,
            limit=limit,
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
            limit,
        )
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except Exception as exc:
        logger.exception("Erro ao consultar dados do medidor %s (ip=%s).", medidor, ip)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erro ao consultar dados no Oracle: {exc}",
        ) from exc

    records = _dataframe_to_records(df)
    logger.info(
        "AUDIT GET /medidores/%s/dados ip=%s status=200 inicio=%s fim=%s limit=%s total=%d",
        medidor,
        ip,
        start_date,
        end_date,
        limit,
        len(records),
    )
    return MedidorDataResponse(
        medidor=medidor,
        colunas=list(df.columns),
        dados=records,
        total=len(records),
    )
