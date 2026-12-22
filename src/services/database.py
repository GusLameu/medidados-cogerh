"""
Módulo de integração com o banco de dados Oracle (esquema ELIPSECONSULTA).

Utiliza `oracledb` em modo Thin (sem necessidade de Oracle Instant Client)
e `python-dotenv` para carregar as credenciais a partir de um arquivo `.env`.
"""
from __future__ import annotations

import logging
import os
import re
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Iterator, Optional

import oracledb
import pandas as pd
from dotenv import load_dotenv

logger = logging.getLogger(__name__)

_SCHEMA_RE = re.compile(r"^[A-Z][A-Z0-9_$#]{0,127}$")


def _validate_schema(schema: str) -> str:
    """Valida o identificador do esquema Oracle (defesa em profundidade)."""
    value = (schema or "").strip().upper()
    if not _SCHEMA_RE.fullmatch(value):
        raise ValueError(f"Identificador de esquema inválido: {schema!r}")
    return value


def _validate_table_name(table_name: str) -> str:
    """Valida nome de tabela antes de interpolar identificadores entre aspas duplas."""
    if not isinstance(table_name, str) or not table_name:
        raise ValueError(f"Identificador de tabela inválido: {table_name!r}")
    if table_name != table_name.strip() or any(ch.isspace() or ord(ch) < 32 for ch in table_name):
        raise ValueError(f"Identificador de tabela inválido: {table_name!r}")
    if len(table_name) > 128:
        raise ValueError(f"Identificador de tabela inválido: {table_name!r}")
    if not all(ch.isalnum() or ch in "_$#" for ch in table_name):
        raise ValueError(f"Identificador de tabela inválido: {table_name!r}")
    return table_name


def _positive_float_env(name: str, default: float) -> float:
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    try:
        value = float(raw)
    except ValueError as exc:
        raise ValueError(f"Variável de ambiente '{name}' deve ser numérica.") from exc
    if value <= 0:
        raise ValueError(f"Variável de ambiente '{name}' deve ser maior que zero.")
    return value


def _positive_int_env(name: str, default: int) -> int:
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    try:
        value = int(raw)
    except ValueError as exc:
        raise ValueError(f"Variável de ambiente '{name}' deve ser inteira.") from exc
    if value <= 0:
        raise ValueError(f"Variável de ambiente '{name}' deve ser maior que zero.")
    return value


@dataclass(frozen=True)
class OracleConfig:
    """Configurações de conexão com o banco Oracle."""

    host: str
    port: int
    service_name: str
    user: str
    password: str
    schema: str = "ELIPSECONSULTA"
    client_lib_dir: Optional[str] = None
    connect_timeout: float = 10.0
    call_timeout: int = 60

    @classmethod
    def from_env(cls) -> OracleConfig:
        """Carrega as configurações a partir das variáveis de ambiente / `.env`."""
        load_dotenv()

        required = {
            "ORACLE_HOST": os.getenv("ORACLE_HOST", "").strip(),
            "ORACLE_SERVICE_NAME": os.getenv("ORACLE_SERVICE_NAME", "").strip(),
            "ORACLE_USER": os.getenv("ORACLE_USER", "").strip(),
            "ORACLE_PASSWORD": os.getenv("ORACLE_PASSWORD", "").strip(),
        }
        missing = [k for k, v in required.items() if not v]
        if missing:
            raise ValueError(
                f"Variáveis de ambiente obrigatórias ausentes no .env: {', '.join(missing)}"
            )

        return cls(
            host=required["ORACLE_HOST"],
            port=int(os.getenv("ORACLE_PORT", "1521")),
            service_name=required["ORACLE_SERVICE_NAME"],
            user=required["ORACLE_USER"],
            password=required["ORACLE_PASSWORD"],
            schema=_validate_schema(os.getenv("ORACLE_SCHEMA", "ELIPSECONSULTA")),
            client_lib_dir=os.getenv("ORACLE_CLIENT_LIB_DIR", "").strip() or None,
            connect_timeout=_positive_float_env("ORACLE_CONNECT_TIMEOUT", 10.0),
            call_timeout=_positive_int_env("ORACLE_CALL_TIMEOUT", 60),
        )

    @property
    def dsn(self) -> str:
        """Retorna o DSN formatado para `oracledb.connect`."""
        return oracledb.makedsn(self.host, self.port, service_name=self.service_name)


_thick_initialized = False


def _ensure_oracle_client(client_lib_dir: Optional[str]) -> None:
    """Inicializa o modo Thick do oracledb uma única vez quando `client_lib_dir` é informado."""
    global _thick_initialized
    if client_lib_dir and not _thick_initialized:
        oracledb.init_oracle_client(lib_dir=client_lib_dir)
        _thick_initialized = True


@contextmanager
def get_connection(config: Optional[OracleConfig] = None) -> Iterator[oracledb.Connection]:
    """
    Context manager que abre e fecha a conexão com o Oracle com segurança.

    Args:
        config: Configuração opcional; se omitida, carrega do `.env`.
    """
    cfg = config or OracleConfig.from_env()
    _ensure_oracle_client(cfg.client_lib_dir)
    conn = oracledb.connect(
        user=cfg.user,
        password=cfg.password,
        dsn=cfg.dsn,
        tcp_connect_timeout=cfg.connect_timeout,
    )
    try:
        conn.call_timeout = int(cfg.call_timeout * 1000)
        yield conn
    finally:
        conn.close()


def test_connection(config: Optional[OracleConfig] = None) -> bool:
    """Testa a conectividade com o banco Oracle."""
    try:
        with get_connection(config) as conn:
            with conn.cursor() as cursor:
                cursor.execute("SELECT 1 FROM DUAL")
                cursor.fetchone()
        return True
    except Exception as exc:
        logger.error("Falha ao testar conexão com o Oracle: %s", exc)
        return False


def list_medidor_tables(
    schema: Optional[str] = None,
    config: Optional[OracleConfig] = None,
) -> list[str]:
    """
    Lista todas as tabelas de medidores (`M_*`, excluindo `*_FIELDS`) no esquema.
    """
    cfg = config or OracleConfig.from_env()
    target_schema = _validate_schema(schema or cfg.schema)

    sql = """
        SELECT TABLE_NAME
        FROM ALL_TABLES
        WHERE OWNER = :owner
          AND TABLE_NAME LIKE 'M\\_%' ESCAPE '\\'
          AND TABLE_NAME NOT LIKE '%\\_FIELDS' ESCAPE '\\'
        ORDER BY TABLE_NAME
    """
    with get_connection(cfg) as conn:
        with conn.cursor() as cursor:
            cursor.execute(sql, owner=target_schema)
            return [row[0] for row in cursor.fetchall()]


def get_medidor_serial_map(
    schema: Optional[str] = None,
    config: Optional[OracleConfig] = None,
) -> dict[str, str]:
    """
    Mapeia `NUMEROSERIE_ATUAL -> TABLE_NAME` para todas as tabelas de medidores
    que possuem a coluna `NUMEROSERIE_ATUAL`.
    """
    cfg = config or OracleConfig.from_env()
    target_schema = _validate_schema(schema or cfg.schema)

    sql_tables = """
        SELECT TABLE_NAME
        FROM ALL_TAB_COLUMNS
        WHERE OWNER = :owner
          AND COLUMN_NAME = 'NUMEROSERIE_ATUAL'
          AND TABLE_NAME LIKE 'M\\_%' ESCAPE '\\'
          AND TABLE_NAME NOT LIKE '%\\_FIELDS' ESCAPE '\\'
        ORDER BY TABLE_NAME
    """
    serial_map: dict[str, str] = {}
    with get_connection(cfg) as conn:
        with conn.cursor() as cursor:
            cursor.execute(sql_tables, owner=target_schema)
            tables = [row[0] for row in cursor.fetchall()]

            for table_name in tables:
                try:
                    safe_table = _validate_table_name(table_name)
                    # Aspas duplas garantem suporte a nomes de tabela com acento (ex: M_AÇUDEGANGORRA)
                    # Identificadores validados por _validate_schema/_validate_table_name.
                    cursor.execute(
                        f'SELECT MAX(NUMEROSERIE_ATUAL) FROM "{target_schema}"."{safe_table}"'  # nosec B608
                    )
                    row = cursor.fetchone()
                    if row and row[0] is not None:
                        serial_map[str(row[0]).strip()] = safe_table
                except oracledb.DatabaseError as exc:
                    logger.warning(
                        "Erro ao consultar número de série na tabela %s.%s: %s",
                        target_schema,
                        table_name,
                        exc,
                    )
    return serial_map


def fetch_medidor_data(
    table_name: str,
    schema: Optional[str] = None,
    limit: Optional[int] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    config: Optional[OracleConfig] = None,
) -> pd.DataFrame:
    """
    Busca os dados de leitura de uma tabela de medidor específica como DataFrame.

    Args:
        table_name: Nome da tabela do medidor.
        schema: Esquema Oracle (padrão do config).
        limit: Limite opcional de linhas (`ROWNUM`).
        start_date: Data inicial no formato `DD/MM/YYYY`.
        end_date: Data final no formato `DD/MM/YYYY`.
        config: Configuração opcional.
    """
    cfg = config or OracleConfig.from_env()
    target_schema = _validate_schema(schema or cfg.schema)
    safe_table = _validate_table_name(table_name)

    allowed_tables = set(list_medidor_tables(schema=target_schema, config=cfg))
    if safe_table not in allowed_tables:
        raise ValueError(
            f"Tabela '{safe_table}' não encontrada no esquema '{target_schema}'."
        )

    conditions: list[str] = []
    params: dict[str, object] = {}

    if start_date and start_date.strip():
        conditions.append("E3TIMESTAMP >= TO_DATE(:start_date, 'DD/MM/YYYY')")
        params["start_date"] = start_date.strip()

    if end_date and end_date.strip():
        conditions.append("E3TIMESTAMP < TO_DATE(:end_date, 'DD/MM/YYYY') + 1")
        params["end_date"] = end_date.strip()

    if limit is not None and limit > 0:
        conditions.append("ROWNUM <= :limit_rows")
        params["limit_rows"] = int(limit)

    # Identificadores validados por _validate_schema/_validate_table_name.
    sql = f'SELECT * FROM "{target_schema}"."{safe_table}"'  # nosec B608
    if conditions:
        sql += " WHERE " + " AND ".join(conditions)
    sql += " ORDER BY E3TIMESTAMP"

    with get_connection(cfg) as conn:
        with conn.cursor() as cursor:
            cursor.execute(sql, params)
            columns = [desc[0] for desc in cursor.description]
            rows = cursor.fetchall()
            return pd.DataFrame(rows, columns=columns)
