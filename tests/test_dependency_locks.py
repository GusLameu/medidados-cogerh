"""Testes de consistência entre requisitos declarados e lockfiles com hashes."""
from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_REQUIREMENT_RE = re.compile(r"^([A-Za-z0-9_.-]+)(?:\[[^\]]+\])?\s*==\s*([^\s;]+)")
_LOCK_RE = re.compile(r"^([A-Za-z0-9_.-]+)\s*==\s*([^\s\\;]+)")
_LOCK_PAIRS = (
    ("requirements.txt", "requirements.lock"),
    ("requirements.txt", "requirements-build.lock"),
    ("requirements-api.txt", "requirements-api.lock"),
    ("requirements-build.txt", "requirements-build.lock"),
    ("requirements-dev.txt", "requirements-dev.lock"),
)


def _normalize(name: str) -> str:
    return name.lower().replace("_", "-")


def _parse_requirements(path: Path) -> dict[str, str]:
    packages: dict[str, str] = {}
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith(("#", "-")):
            continue
        match = _REQUIREMENT_RE.match(line)
        if match:
            packages[_normalize(match.group(1))] = match.group(2)
    return packages


def _parse_lock(path: Path) -> dict[str, str]:
    packages: dict[str, str] = {}
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        match = _LOCK_RE.match(raw_line)
        if match:
            packages[_normalize(match.group(1))] = match.group(2)
    return packages


class DependencyLockTests(unittest.TestCase):
    def test_direct_requirements_match_lockfiles(self) -> None:
        for requirements_file, lock_file in _LOCK_PAIRS:
            requirements = _parse_requirements(ROOT / requirements_file)
            lock = _parse_lock(ROOT / lock_file)
            self.assertTrue(requirements, f"Nenhum requisito encontrado em {requirements_file}")
            for package, version in requirements.items():
                with self.subTest(requirements=requirements_file, lock=lock_file, package=package):
                    self.assertIn(
                        package,
                        lock,
                        f"{package} de {requirements_file} ausente em {lock_file}",
                    )
                    self.assertEqual(
                        lock[package],
                        version,
                        f"{package} divergente entre {requirements_file} e {lock_file}",
                    )


if __name__ == "__main__":
    unittest.main()
