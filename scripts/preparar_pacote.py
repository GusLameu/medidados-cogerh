"""Prepara o pacote distribuível do Medidados após o build do PyInstaller.

Valida os recursos embutidos no executável e grava, ao lado do ``Medidados.exe``,
um ``.env`` contendo somente as variáveis do cliente (URL/chave da API).
"""
from __future__ import annotations

import argparse
import math
import os
import sys
from pathlib import Path
from urllib.parse import urlparse

ALLOWED_ENV_KEYS = (
    "MEDIDADOS_API_URL",
    "MEDIDADOS_API_KEY",
    "MEDIDADOS_API_TIMEOUT",
)
_LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}
_PLACEHOLDER_KEYS = {
    "",
    "sua-chave-real",
    "sua-chave-interna",
    "troque-por-uma-chave-interna",
}
_REQUIRED_ASSETS = (
    "logo.ico",
    "Medidores - 2026.xlsx",
    "src/core/column_mappings.json",
)


class PackagingError(ValueError):
    """Erro de validação do pacote ou da configuração do cliente."""


def parse_client_env(text: str) -> dict[str, str]:
    """Lê o conteúdo de um arquivo .env aceitando somente chaves do cliente."""
    values: dict[str, str] = {}
    for line_number, raw_line in enumerate(text.splitlines(), start=1):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if "=" not in line:
            raise PackagingError(f"Linha {line_number} inválida no .env do cliente.")
        key, value = line.split("=", 1)
        key = key.strip()
        if key not in ALLOWED_ENV_KEYS:
            raise PackagingError(
                f"Chave não permitida no .env do cliente: {key}. "
                f"Use apenas: {', '.join(ALLOWED_ENV_KEYS)}."
            )
        if key in values:
            raise PackagingError(f"Chave duplicada no .env do cliente: {key}.")
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
            value = value[1:-1].strip()
        values[key] = value
    return values


def validate_client_env(values: dict[str, str]) -> dict[str, str]:
    """Valida URL, chave e timeout do cliente antes de gerar o .env do pacote."""
    base_url = values.get("MEDIDADOS_API_URL", "").strip().rstrip("/")
    if not base_url:
        raise PackagingError("MEDIDADOS_API_URL é obrigatória no .env do cliente.")
    parsed = urlparse(base_url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise PackagingError("MEDIDADOS_API_URL deve ser uma URL http/https válida.")
    if parsed.username or parsed.password:
        raise PackagingError("MEDIDADOS_API_URL não deve conter credenciais.")
    host = (parsed.hostname or "").lower()
    if parsed.scheme == "http" and host not in _LOCAL_HOSTS:
        raise PackagingError("MEDIDADOS_API_URL deve usar HTTPS fora de localhost.")

    api_key = values.get("MEDIDADOS_API_KEY", "").strip()
    if api_key in _PLACEHOLDER_KEYS:
        raise PackagingError(
            "MEDIDADOS_API_KEY ausente ou com valor de exemplo no .env do cliente."
        )

    timeout_raw = values.get("MEDIDADOS_API_TIMEOUT", "").strip()
    timeout = 30.0
    if timeout_raw:
        try:
            timeout = float(timeout_raw)
        except ValueError as exc:
            raise PackagingError("MEDIDADOS_API_TIMEOUT deve ser numérico.") from exc
        if not math.isfinite(timeout) or timeout <= 0:
            raise PackagingError("MEDIDADOS_API_TIMEOUT deve ser maior que zero.")

    validated = {
        "MEDIDADOS_API_URL": base_url,
        "MEDIDADOS_API_KEY": api_key,
    }
    if timeout_raw:
        validated["MEDIDADOS_API_TIMEOUT"] = f"{timeout:g}"
    return validated


def _find_asset(dist_dir: Path, relative_path: str) -> Path | None:
    candidates = (
        dist_dir / "_internal" / relative_path,
        dist_dir / relative_path,
    )
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return None


def prepare_distribution(dist_dir: Path, env_source: Path) -> Path:
    """Valida o build e grava o .env do cliente ao lado do executável."""
    if not (dist_dir / "Medidados.exe").is_file():
        raise PackagingError(f"Executável não encontrado em {dist_dir}.")
    for asset in _REQUIRED_ASSETS:
        if _find_asset(dist_dir, asset) is None:
            raise PackagingError(f"Recurso ausente no pacote: {asset}.")
    if not env_source.is_file():
        raise PackagingError(
            f"Arquivo de configuração do cliente não encontrado: {env_source}. "
            "Crie-o com MEDIDADOS_API_URL e MEDIDADOS_API_KEY."
        )

    values = parse_client_env(env_source.read_text(encoding="utf-8-sig"))
    validated = validate_client_env(values)

    destination = dist_dir / ".env"
    unexpected_envs = [
        path
        for path in dist_dir.rglob(".env*")
        if path.is_file() and path != destination
    ]
    if unexpected_envs:
        raise PackagingError(
            "Há arquivos .env indevidos no pacote: "
            + ", ".join(str(path) for path in unexpected_envs)
        )

    lines = [f"{key}={validated[key]}\n" for key in ALLOWED_ENV_KEYS if key in validated]
    destination.write_text("".join(lines), encoding="utf-8", newline="\n")
    try:
        os.chmod(destination, 0o600)
    except OSError:
        pass
    return destination


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dist", default="dist/Medidados", help="Pasta gerada pelo PyInstaller.")
    parser.add_argument(
        "--env",
        default=".env.cliente",
        help="Arquivo com a configuração do cliente (somente chaves MEDIDADOS_*).",
    )
    args = parser.parse_args(argv)
    try:
        destination = prepare_distribution(Path(args.dist), Path(args.env))
    except PackagingError as exc:
        print(f"ERRO: {exc}", file=sys.stderr)
        return 1
    print(f"Pacote validado e configuração do cliente gravada em: {destination}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
