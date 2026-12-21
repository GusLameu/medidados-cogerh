"""Endpoints de consulta aos medidores no Oracle."""
from __future__ import annotations

import logging
from datetime import datetime
from typing import Optional

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Query, status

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


@router.get("/tabelas", response_model=TablesResponse)
def get_tabelas() -> TablesResponse:
    """Lista todas as tabelas de medidores disponíveis no Oracle."""
    try:
        tabelas = list_medidor_tables()
        return TablesResponse(tabelas=tabelas, total=len(tabelas))
    except Exception as exc:
        logger.exception("Erro ao listar tabelas de medidores.")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erro ao consultar tabelas no Oracle: {exc}",
        ) from exc


@router.get("/seriais", response_model=SerialMapResponse)
def get_seriais() -> SerialMapResponse:
    """Retorna o mapeamento NUMEROSERIE_ATUAL -> TABLE_NAME."""
    try:
        seriais = get_medidor_serial_map()
        return SerialMapResponse(seriais=seriais, total=len(seriais))
    except Exception as exc:
        logger.exception("Erro ao consultar mapa de seriais.")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erro ao consultar seriais no Oracle: {exc}",
        ) from exc


@router.get("/{medidor}/dados", response_model=MedidorDataResponse)
def get_medidor_dados(
    medidor: str,
    data_inicio: Optional[str] = Query(default=None, description="Data inicial (DD/MM/YYYY)"),
    data_fim: Optional[str] = Query(default=None, description="Data final (DD/MM/YYYY)"),
    limit: Optional[int] = Query(default=None, ge=1, description="Limite opcional de linhas"),
) -> MedidorDataResponse:
    """Consulta os dados de leitura de um medidor por período."""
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
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except Exception as exc:
        logger.exception("Erro ao consultar dados do medidor %s.", medidor)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erro ao consultar dados no Oracle: {exc}",
        ) from exc

    records = _dataframe_to_records(df)
    return MedidorDataResponse(
        medidor=medidor,
        colunas=list(df.columns),
        dados=records,
        total=len(records),
    )
