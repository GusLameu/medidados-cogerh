"""Aplicação FastAPI interna do Medidados."""
from __future__ import annotations

import os

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.routers.medidores import router as medidores_router
from api.schemas import HealthResponse
from src.services.database import test_connection

load_dotenv()

app = FastAPI(
    title="Medidados API",
    description="API interna para consulta de dados de medidores no Oracle (ELIPSECONSULTA).",
    version="1.0.0",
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

app.include_router(medidores_router)


@app.get("/health", response_model=HealthResponse, tags=["health"])
def health_check() -> HealthResponse:
    """Verifica o status da API e a conectividade com o Oracle."""
    oracle_ok = test_connection()
    return HealthResponse(
        status="ok" if oracle_ok else "degraded",
        oracle=oracle_ok,
    )
