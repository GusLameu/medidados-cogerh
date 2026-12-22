"""Testes do cliente HTTP da API interna (validação de URL e transporte)."""
from __future__ import annotations

import os
import unittest
from unittest.mock import patch

from src.services import api_client
from src.services.api_client import ApiConfig, fetch_medidor_data


class _FakeResponse:
    def __init__(self, status_code: int = 200, payload: dict | None = None) -> None:
        self.status_code = status_code
        self._payload = payload or {"colunas": [], "dados": []}

    def json(self) -> dict:
        return self._payload

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")


class _FakeClient:
    def __init__(self, response: _FakeResponse | None = None) -> None:
        self.calls: list[tuple[str, dict | None]] = []
        self._response = response or _FakeResponse()

    def __enter__(self) -> "_FakeClient":
        return self

    def __exit__(self, *args) -> bool:
        return False

    def get(self, path: str, params: dict | None = None) -> _FakeResponse:
        self.calls.append((path, params))
        return self._response


class ApiClientConfigTests(unittest.TestCase):
    def test_requires_https_outside_localhost(self) -> None:
        with self.assertRaises(ValueError):
            ApiConfig(base_url="http://api.interno.local:8000")

    def test_allows_https_and_http_localhost(self) -> None:
        self.assertEqual(
            ApiConfig(base_url="https://api.interno.local/").base_url,
            "https://api.interno.local",
        )
        for url in (
            "http://localhost:8000",
            "http://127.0.0.1:8000",
            "http://[::1]:8000",
        ):
            with self.subTest(url=url):
                self.assertEqual(ApiConfig(base_url=url).base_url, url)

    def test_rejects_invalid_urls_credentials_and_timeout(self) -> None:
        for url in (
            "",
            "ftp://api.interno.local",
            "https://",
            "https://user:pass@api.interno.local",
        ):
            with self.subTest(url=url):
                with self.assertRaises(ValueError):
                    ApiConfig(base_url=url)
        with self.assertRaises(ValueError):
            ApiConfig(base_url="https://api.interno.local", timeout=0)

    def test_from_env_rejects_non_numeric_timeout(self) -> None:
        env = {
            "MEDIDADOS_API_URL": "https://api.interno.local",
            "MEDIDADOS_API_KEY": "test-key",
            "MEDIDADOS_API_TIMEOUT": "abc",
        }
        with patch.dict(os.environ, env, clear=False):
            with self.assertRaises(ValueError):
                ApiConfig.from_env()

    def test_from_env_loads_dotenv_from_client_path(self) -> None:
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as tmp:
            env_file = Path(tmp) / ".env"
            env_file.write_text(
                "MEDIDADOS_API_URL=https://api.interno.local\n"
                "MEDIDADOS_API_KEY=chave-teste\n"
                "MEDIDADOS_API_TIMEOUT=12\n",
                encoding="utf-8",
            )
            with (
                patch.dict(os.environ, {}, clear=True),
                patch.object(api_client, "_env_file_path", return_value=env_file),
            ):
                cfg = ApiConfig.from_env()

        self.assertEqual(cfg.base_url, "https://api.interno.local")
        self.assertEqual(cfg.api_key, "chave-teste")
        self.assertEqual(cfg.timeout, 12.0)

    def test_env_file_path_frozen_uses_executable_dir(self) -> None:
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as tmp:
            exe_path = Path(tmp) / "Medidados.exe"
            with (
                patch.object(api_client.sys, "frozen", True, create=True),
                patch.object(api_client.sys, "executable", str(exe_path)),
            ):
                self.assertEqual(
                    api_client._env_file_path(),
                    (Path(tmp) / ".env").resolve(),
                )

    def test_client_disables_redirects(self) -> None:
        client = api_client._build_client(ApiConfig(base_url="https://api.interno.local"))
        try:
            self.assertFalse(client.follow_redirects)
            self.assertEqual(client.headers.get("X-API-Key"), None)
        finally:
            client.close()

    def test_table_name_is_url_encoded(self) -> None:
        fake = _FakeClient()
        cfg = ApiConfig(base_url="https://api.interno.local", api_key="test-key")
        with patch.object(api_client, "_build_client", return_value=fake):
            fetch_medidor_data("M_AÇUDEGANGORRA/1", config=cfg, limit=10)

        self.assertEqual(fake.calls[0][0], "/medidores/M_A%C3%87UDEGANGORRA%2F1/dados")
        self.assertEqual(fake.calls[0][1], {"limit": 10})

    def test_handles_auth_and_rate_limit_errors(self) -> None:
        cfg = ApiConfig(base_url="https://api.interno.local")
        with patch.object(
            api_client, "_build_client", return_value=_FakeClient(_FakeResponse(401))
        ):
            with self.assertRaises(PermissionError):
                fetch_medidor_data("M_TESTE", config=cfg)
        with patch.object(
            api_client, "_build_client", return_value=_FakeClient(_FakeResponse(429))
        ):
            with self.assertRaises(RuntimeError):
                fetch_medidor_data("M_TESTE", config=cfg)


if __name__ == "__main__":
    unittest.main()
