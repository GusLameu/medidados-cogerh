"""Testes de segurança e limites da API interna."""
from __future__ import annotations

import os
import unittest
from unittest.mock import patch

import pandas as pd

# Configuração de teste deve ser definida antes de importar a aplicação.
os.environ.update({
    "MEDIDADOS_API_KEY": "test-api-key",
    "MEDIDADOS_API_KEYS": "",
    "MEDIDADOS_RATE_LIMIT_ENABLED": "false",
    "MEDIDADOS_ENABLE_DOCS": "false",
    "MEDIDADOS_HEALTH_CACHE_SECONDS": "15",
    "MEDIDADOS_MAX_LIMIT": "100",
    "MEDIDADOS_DEFAULT_LIMIT": "20",
    "MEDIDADOS_MAX_DATE_RANGE_DAYS": "30",
})

from fastapi.testclient import TestClient  # noqa: E402

from api import rate_limit  # noqa: E402
from api.main import app, clear_health_cache  # noqa: E402
from src.services.database import _validate_schema, _validate_table_name  # noqa: E402

_ENV_KEYS = (
    "MEDIDADOS_API_KEY",
    "MEDIDADOS_API_KEYS",
    "MEDIDADOS_ALLOW_NO_AUTH",
    "MEDIDADOS_RATE_LIMIT_ENABLED",
    "MEDIDADOS_RATE_LIMIT_REQUESTS",
    "MEDIDADOS_HEALTH_RATE_LIMIT_REQUESTS",
    "MEDIDADOS_RATE_LIMIT_WINDOW_SECONDS",
    "MEDIDADOS_ENABLE_DOCS",
    "MEDIDADOS_HEALTH_CACHE_SECONDS",
    "MEDIDADOS_MAX_LIMIT",
    "MEDIDADOS_DEFAULT_LIMIT",
    "MEDIDADOS_MAX_DATE_RANGE_DAYS",
)

_AUTH = {"X-API-Key": "test-api-key"}


class ApiSecurityTests(unittest.TestCase):
    def setUp(self) -> None:
        self._backup = {key: os.environ.get(key) for key in _ENV_KEYS}
        os.environ.update({
            "MEDIDADOS_API_KEY": "test-api-key",
            "MEDIDADOS_API_KEYS": "",
            "MEDIDADOS_RATE_LIMIT_ENABLED": "false",
            "MEDIDADOS_HEALTH_CACHE_SECONDS": "15",
            "MEDIDADOS_MAX_LIMIT": "100",
            "MEDIDADOS_DEFAULT_LIMIT": "20",
            "MEDIDADOS_MAX_DATE_RANGE_DAYS": "30",
        })
        os.environ.pop("MEDIDADOS_ALLOW_NO_AUTH", None)
        rate_limit.reset()
        clear_health_cache()
        self.client = TestClient(app)

    def tearDown(self) -> None:
        rate_limit.reset()
        clear_health_cache()
        for key, value in self._backup.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value

    def test_health_uses_cache_and_security_headers(self) -> None:
        with patch("api.main.test_connection", return_value=True) as oracle_mock:
            first = self.client.get("/health")
            second = self.client.get("/health")

        self.assertEqual(first.status_code, 200)
        self.assertEqual(first.json(), {"status": "ok", "oracle": True})
        self.assertEqual(second.status_code, 200)
        self.assertEqual(oracle_mock.call_count, 1)
        self.assertEqual(first.headers.get("Cache-Control"), "no-store")
        self.assertEqual(first.headers.get("X-Content-Type-Options"), "nosniff")
        self.assertEqual(first.headers.get("X-Frame-Options"), "DENY")

    def test_health_live_does_not_touch_oracle(self) -> None:
        with patch("api.main.test_connection", side_effect=AssertionError("não deve ser chamado")):
            resp = self.client.get("/health/live")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json(), {"status": "ok"})

    def test_requires_valid_api_key(self) -> None:
        resp_missing = self.client.get("/medidores/tabelas")
        resp_wrong = self.client.get("/medidores/tabelas", headers={"X-API-Key": "errada"})
        with patch("api.routers.medidores.list_medidor_tables", return_value=["M_TESTE"]):
            resp_ok = self.client.get("/medidores/tabelas", headers=_AUTH)

        self.assertEqual(resp_missing.status_code, 401)
        self.assertEqual(resp_wrong.status_code, 401)
        self.assertEqual(resp_ok.status_code, 200)
        self.assertEqual(resp_ok.json(), {"tabelas": ["M_TESTE"], "total": 1})

    def test_fail_closed_without_keys_and_no_bypass_flag(self) -> None:
        os.environ["MEDIDADOS_API_KEY"] = ""
        os.environ["MEDIDADOS_API_KEYS"] = ""
        os.environ["MEDIDADOS_ALLOW_NO_AUTH"] = "true"

        resp = self.client.get("/medidores/tabelas", headers=_AUTH)
        self.assertEqual(resp.status_code, 503)

    def test_docs_and_openapi_disabled_by_default(self) -> None:
        for path in ("/docs", "/redoc", "/openapi.json"):
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 404)

    def test_internal_error_does_not_expose_details(self) -> None:
        secret_detail = "ORA-00942: tabela ELIPSECONSULTA.M_SEGREDO não existe"
        with patch("api.routers.medidores.list_medidor_tables", side_effect=RuntimeError(secret_detail)):
            resp = self.client.get("/medidores/tabelas", headers=_AUTH)

        self.assertEqual(resp.status_code, 500)
        detail = resp.json().get("detail", "")
        self.assertIn("Código de referência", detail)
        self.assertNotIn("ORA-00942", detail)
        self.assertNotIn("M_SEGREDO", detail)

    def test_date_validation_and_range_limit(self) -> None:
        with patch("api.routers.medidores.fetch_medidor_data", return_value=pd.DataFrame()):
            bad_format = self.client.get(
                "/medidores/M_TESTE/dados",
                params={"data_inicio": "2026-01-01"},
                headers=_AUTH,
            )
            reversed_range = self.client.get(
                "/medidores/M_TESTE/dados",
                params={"data_inicio": "10/02/2026", "data_fim": "01/02/2026"},
                headers=_AUTH,
            )
            too_long = self.client.get(
                "/medidores/M_TESTE/dados",
                params={"data_inicio": "01/01/2026", "data_fim": "02/02/2026"},
                headers=_AUTH,
            )

        self.assertEqual(bad_format.status_code, 400)
        self.assertEqual(reversed_range.status_code, 400)
        self.assertEqual(too_long.status_code, 400)
        self.assertIn("30 dias", too_long.json().get("detail", ""))

    def test_limit_default_max_and_validation(self) -> None:
        empty_df = pd.DataFrame(columns=["E3TIMESTAMP", "Vazao"])
        with patch("api.routers.medidores.fetch_medidor_data", return_value=empty_df) as fetch_mock:
            default_resp = self.client.get("/medidores/M_TESTE/dados", headers=_AUTH)
            custom_resp = self.client.get(
                "/medidores/M_TESTE/dados", params={"limit": 50}, headers=_AUTH
            )
            exceed_resp = self.client.get(
                "/medidores/M_TESTE/dados", params={"limit": 101}, headers=_AUTH
            )
            zero_resp = self.client.get(
                "/medidores/M_TESTE/dados", params={"limit": 0}, headers=_AUTH
            )

        self.assertEqual(default_resp.status_code, 200)
        self.assertEqual(custom_resp.status_code, 200)
        self.assertEqual(exceed_resp.status_code, 422)
        self.assertEqual(zero_resp.status_code, 422)
        self.assertEqual(fetch_mock.call_args_list[0].kwargs["limit"], 20)
        self.assertEqual(fetch_mock.call_args_list[1].kwargs["limit"], 50)

    def test_rate_limit_general_and_health(self) -> None:
        os.environ.update({
            "MEDIDADOS_RATE_LIMIT_ENABLED": "true",
            "MEDIDADOS_RATE_LIMIT_REQUESTS": "2",
            "MEDIDADOS_HEALTH_RATE_LIMIT_REQUESTS": "1",
            "MEDIDADOS_RATE_LIMIT_WINDOW_SECONDS": "60",
        })
        rate_limit.reset()

        with patch("api.main.test_connection", return_value=True):
            health_first = self.client.get("/health")
            health_second = self.client.get("/health")
        general_first = self.client.get("/medidores/tabelas")
        general_second = self.client.get("/medidores/tabelas")
        general_third = self.client.get("/medidores/tabelas")

        self.assertEqual(health_first.status_code, 200)
        self.assertEqual(health_second.status_code, 429)
        self.assertIn("Retry-After", health_second.headers)
        self.assertEqual(general_first.status_code, 401)
        self.assertEqual(general_second.status_code, 401)
        self.assertEqual(general_third.status_code, 429)
        self.assertIn("Retry-After", general_third.headers)

    def test_identifier_validation(self) -> None:
        self.assertEqual(_validate_schema("elipseconsulta"), "ELIPSECONSULTA")
        self.assertEqual(_validate_table_name("M_AÇUDEGANGORRA"), "M_AÇUDEGANGORRA")
        for invalid in ("", "ELIP; DROP TABLE X", "ESQUEMA-1", 'M_TESTE"'):
            with self.subTest(invalid=invalid):
                with self.assertRaises(ValueError):
                    _validate_schema(invalid)
        for invalid in ("", "M_X; DROP TABLE Y", 'M_X"', "M X", "M_X\n"):
            with self.subTest(invalid=invalid):
                with self.assertRaises(ValueError):
                    _validate_table_name(invalid)


if __name__ == "__main__":
    unittest.main()
