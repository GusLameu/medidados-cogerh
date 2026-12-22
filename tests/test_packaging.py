"""Testes da preparação do pacote distribuível (configuração do cliente)."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from scripts.preparar_pacote import (
    PackagingError,
    parse_client_env,
    prepare_distribution,
    validate_client_env,
)


class PackagingTests(unittest.TestCase):
    def test_accepts_only_client_keys(self) -> None:
        values = parse_client_env(
            "# comentario\n"
            "MEDIDADOS_API_URL=https://api.interno.local\n"
            "MEDIDADOS_API_KEY=chave-real\n"
            "MEDIDADOS_API_TIMEOUT=15\n"
        )
        validated = validate_client_env(values)
        self.assertEqual(
            validated,
            {
                "MEDIDADOS_API_URL": "https://api.interno.local",
                "MEDIDADOS_API_KEY": "chave-real",
                "MEDIDADOS_API_TIMEOUT": "15",
            },
        )

    def test_rejects_server_oracle_keys(self) -> None:
        with self.assertRaises(PackagingError):
            parse_client_env(
                "MEDIDADOS_API_URL=https://api.interno.local\n"
                "MEDIDADOS_API_KEY=chave-real\n"
                "ORACLE_PASSWORD=segredo\n"
            )

    def test_rejects_placeholder_key_and_insecure_http(self) -> None:
        for placeholder in (
            "troque-por-uma-chave-interna",
            "sua-chave-real",
        ):
            with self.subTest(placeholder=placeholder):
                with self.assertRaises(PackagingError):
                    validate_client_env(
                        {
                            "MEDIDADOS_API_URL": "https://api.interno.local",
                            "MEDIDADOS_API_KEY": placeholder,
                        }
                    )
        with self.assertRaises(PackagingError):
            validate_client_env(
                {
                    "MEDIDADOS_API_URL": "http://api.interno.local",
                    "MEDIDADOS_API_KEY": "chave-real",
                }
            )

    def test_prepare_distribution_writes_only_client_env(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            dist = root / "dist" / "Medidados"
            internal = dist / "_internal"
            (internal / "src" / "core").mkdir(parents=True)
            (dist / "Medidados.exe").write_bytes(b"exe")
            (internal / "logo.ico").write_bytes(b"ico")
            (internal / "Medidores - 2026.xlsx").write_bytes(b"xlsx")
            (internal / "src" / "core" / "column_mappings.json").write_text(
                "{}", encoding="utf-8"
            )
            source = root / ".env.cliente"
            source.write_text(
                "MEDIDADOS_API_URL=https://api.interno.local\n"
                "MEDIDADOS_API_KEY=chave-real\n",
                encoding="utf-8",
            )

            destination = prepare_distribution(dist, source)

            self.assertEqual(destination, dist / ".env")
            self.assertEqual(
                destination.read_text(encoding="utf-8"),
                "MEDIDADOS_API_URL=https://api.interno.local\n"
                "MEDIDADOS_API_KEY=chave-real\n",
            )


if __name__ == "__main__":
    unittest.main()
